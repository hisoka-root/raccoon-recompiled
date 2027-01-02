// The Linux release's AppRun. It builds the game from the player's own copy, which is why the
// release holds no game code, and then runs it. The Windows counterpart is setup_main.cpp.
//
// The program and build-kit/ sit in the AppImage. Everything it writes goes beside them when they
// have been unpacked into a folder, as RecompLauncher does, and under XDG_DATA_HOME when the
// AppImage is run directly, because its own folder is then read-only: built/ (the game), cache/
// (Ubuntu's libraries), work/ (removed after a build), user/ (saves) and setup.log.

#include <dlfcn.h>
#include <signal.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <unistd.h>

#include <array>
#include <cstdint>  // excrypt_sha2.h uses these types without including them
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <functional>
#include <string>
#include <string_view>
#include <vector>

#include <excrypt_sha2.h>

#include "launcher/game_folder.h"
#include "launcher/setup_plan.h"

namespace fs = std::filesystem;

namespace {

constexpr char kBuiltProgram[] = "raccoon_recompiled";
constexpr std::string_view kGameFlag = "--game_data_root=";
constexpr char kUpdateFlag[] = "--title-update=";
constexpr std::uintmax_t kNeededBytes = 6ull * 1024 * 1024 * 1024;

void Say(const std::string& line) {
  std::fputs((line + "\n").c_str(), stdout);
  std::fflush(stdout);
}

void Progress(double share, const std::string& what) {
  std::array<char, 32> number{};
  std::snprintf(number.data(), number.size(), "progress %.3f ", share);
  Say(number.data() + what);
}

std::string Env(const char* name) {
  const char* value = std::getenv(name);
  return value ? value : "";
}

std::string ReadText(const fs::path& file) {
  std::ifstream stream(file, std::ios::binary);
  return std::string(std::istreambuf_iterator<char>(stream), {});
}

bool WriteText(const fs::path& file, const std::string& text) {
  std::ofstream stream(file, std::ios::binary);
  stream << text;
  return stream.good();
}

std::string HashFile(const fs::path& path) {
  std::ifstream file(path, std::ios::binary);
  if (!file) {
    return {};
  }
  EXCRYPT_SHA256_STATE state{};
  ExCryptSha256Init(&state);
  std::vector<char> buffer(1 << 20);
  while (file.read(buffer.data(), static_cast<std::streamsize>(buffer.size())) ||
         file.gcount() > 0) {
    ExCryptSha256Update(&state, reinterpret_cast<const uint8_t*>(buffer.data()),
                        static_cast<uint32_t>(file.gcount()));
  }
  std::array<uint8_t, 32> digest{};
  ExCryptSha256Final(&state, digest.data(), static_cast<uint32_t>(digest.size()));
  if (file.bad()) {
    return {};
  }
  constexpr char kHex[] = "0123456789abcdef";
  std::string text;
  for (const uint8_t byte : digest) {
    text += kHex[byte >> 4];
    text += kHex[byte & 15];
  }
  return text;
}

// The process group of the running build tool, ended with this program so cancelling setup leaves
// nothing running.
volatile sig_atomic_t g_child_group = 0;

void EndChildren(int signal_number) {
  if (g_child_group > 0) {
    kill(-g_child_group, SIGTERM);
  }
  _exit(128 + signal_number);
}

// Runs a program and returns its exit code, or -1 if it could not start. With on_line set, its
// output is read line by line instead of going to this program's output.
int Run(const std::vector<std::string>& command, const fs::path& folder,
        const std::function<void(const std::string&)>& on_line = {}) {
  std::vector<char*> arguments;
  for (const std::string& argument : command) {
    arguments.push_back(const_cast<char*>(argument.c_str()));
  }
  arguments.push_back(nullptr);

  int ends[2] = {-1, -1};
  if (on_line && pipe(ends) != 0) {
    return -1;
  }
  const pid_t child = fork();
  if (child < 0) {
    return -1;
  }
  if (child == 0) {
    setpgid(0, 0);
    prctl(PR_SET_PDEATHSIG, SIGTERM);
    signal(SIGINT, SIG_DFL);
    signal(SIGTERM, SIG_DFL);
    signal(SIGHUP, SIG_DFL);
    if (on_line) {
      dup2(ends[1], STDOUT_FILENO);
      dup2(ends[1], STDERR_FILENO);
      close(ends[0]);
      close(ends[1]);
    }
    if (chdir(folder.c_str()) == 0) {
      execvp(arguments.front(), arguments.data());
    }
    _exit(127);
  }
  setpgid(child, child);
  g_child_group = child;

  if (on_line) {
    close(ends[1]);
    std::string pending;
    std::array<char, 4096> chunk{};
    ssize_t count = 0;
    while ((count = read(ends[0], chunk.data(), chunk.size())) > 0) {
      pending.append(chunk.data(), static_cast<size_t>(count));
      for (size_t at; (at = pending.find_first_of("\r\n")) != std::string::npos;) {
        if (at > 0) {
          on_line(pending.substr(0, at));
        }
        pending.erase(0, at + 1);
      }
    }
    if (!pending.empty()) {
      on_line(pending);
    }
    close(ends[0]);
  }

  int status = 0;
  const bool waited = waitpid(child, &status, 0) == child;
  g_child_group = 0;
  if (!waited) {
    return -1;
  }
  return WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
}

struct Install {
  fs::path program;  // Holds this program and build-kit/. Read-only when the AppImage is mounted.
  fs::path root;     // Everything written goes here.
  fs::path kit() const { return program / "build-kit"; }
  fs::path built() const { return root / "built"; }
  fs::path work() const { return root / "work"; }
  fs::path sysroot() const { return root / "cache" / "ubuntu"; }
  fs::path log() const { return root / "setup.log"; }

  std::string Version() const { return ReadText(kit() / "version.txt"); }
  bool UpToDate(const fs::path& title_update) const {
    std::error_code error;
    return fs::is_regular_file(built() / kBuiltProgram, error) && !Version().empty() &&
           ReadText(built() / "build.txt") == orc::BuildStamp(Version(), title_update);
  }
};

Install FindInstall() {
  std::error_code error;
  const fs::path program = fs::read_symlink("/proc/self/exe", error).parent_path();
  // APPIMAGE is set only when the image is mounted and run, not when it has been unpacked.
  if (Env("APPIMAGE").empty()) {
    return {program, program};
  }
  fs::path data = Env("XDG_DATA_HOME");
  if (data.empty()) {
    data = fs::path(Env("HOME")) / ".local" / "share";
  }
  return {program, data / "raccoon-recompiled"};
}

enum ExitCode { kDone = 0, kFailed = 1, kWrongGame = 3 };

// Only the reason is printed: compiler messages can quote the translated game, and the launcher
// offers the last lines for pasting to us.
int Fail(const std::string& reason) {
  Say(reason);
  return kFailed;
}

// Runs one build tool, keeping its output in setup.log.
bool Step(std::ofstream& log, const std::vector<std::string>& command, const fs::path& folder,
          const std::function<void(const std::string&)>& watch = {}) {
  log << "\n> " << command.front() << std::endl;
  const int code = Run(command, folder, [&](const std::string& line) {
    log << line << '\n';
    if (watch) {
      watch(line);
    }
  });
  log << "exit code " << code << std::endl;
  return code == 0;
}

// The build sees the release's own tools and the downloaded libraries, not the PC's compiler
// settings.
void IsolateEnvironment(const fs::path& kit) {
  const std::string path = (kit / "tools" / "llvm" / "bin").string() + ":" +
                           (kit / "tools" / "cmake" / "bin").string() + ":" +
                           (kit / "tools" / "ninja").string() + ":/usr/bin:/bin";
  setenv("PATH", path.c_str(), 1);
  const std::string libraries = (kit / "tools" / "lib").string() + ":" + (kit / "runtime").string() +
                                ":" + (kit / "sdk" / "lib").string();
  setenv("LD_LIBRARY_PATH", libraries.c_str(), 1);
  for (const char* name :
       {"CC", "CXX", "CFLAGS", "CXXFLAGS", "CPPFLAGS", "LDFLAGS", "CPATH", "C_INCLUDE_PATH",
        "CPLUS_INCLUDE_PATH", "LIBRARY_PATH", "CMAKE_PREFIX_PATH", "CMAKE_GENERATOR",
        "CMAKE_TOOLCHAIN_FILE", "LD_PRELOAD"}) {
    unsetenv(name);
  }
}

bool DownloadLibraries(const Install& install, std::ofstream& log) {
  Progress(0.05, "Downloading Ubuntu's C and Linux libraries (about 10 MB)");
  // The script does nothing when the folder already holds this list's packages.
  return Step(log,
              {(install.kit() / "tools" / "cmake" / "bin" / "cmake").string(),
               "-DORC_KIT=" + install.kit().string(),
               "-DORC_SYSROOT=" + install.sysroot().string(), "-P",
               (install.kit() / "source" / "fetch_sysroot.cmake").string()},
              install.root);
}

bool CopyBuiltGame(const Install& install, const fs::path& build) {
  std::error_code error;
  fs::remove_all(install.built(), error);
  fs::create_directories(install.built(), error);
  const auto copy = [](const fs::path& source, const fs::path& folder) {
    std::error_code failed;
    fs::create_directories(folder, failed);
    // Follows links, so each name the loader asks for is a whole file.
    fs::copy_file(source, folder / source.filename(), fs::copy_options::overwrite_existing, failed);
    return !failed;
  };
  bool copied = true;
  for (const auto& entry : fs::directory_iterator(build, error)) {
    const std::string name = entry.path().filename().string();
    if (entry.is_regular_file() &&
        (name == kBuiltProgram || name.find(".so") != std::string::npos)) {
      copied = copy(entry.path(), install.built()) && copied;
    }
  }
  if (error) {
    return false;
  }
  // Kept apart: they are used only on a PC whose own C++ library is older.
  for (const auto& entry : fs::directory_iterator(install.kit() / "runtime", error)) {
    copied = copy(entry.path(), install.built() / "compat") && copied;
  }
  return copied && !error;
}

unsigned long long PhysicalMemory() {
  const long pages = sysconf(_SC_PHYS_PAGES);
  const long size = sysconf(_SC_PAGE_SIZE);
  return pages > 0 && size > 0 ? static_cast<unsigned long long>(pages) * size : 0;
}

// Where a player who starts the program by hand, or from a launcher, can put the update package.
fs::path UpdateFolder(const Install& install) {
  const std::string data = Env("RECOMPLAUNCHER_DATA");
  return (data.empty() ? install.root / "user" : fs::path(data)) / "update";
}

// Unpacks the update into the work folder and puts the executables the game is translated from,
// with their patches, into one folder. The player's files are only read.
bool ApplyTitleUpdate(const Install& install, std::ofstream& log, const fs::path& package,
                      const fs::path& game_root, fs::path& translate_root) {
  const fs::path unpacked = install.work() / "update";
  if (!Step(log,
            {(install.kit() / "sdk" / "bin" / "rexglue").string(), "vfs", "dump", package.string(),
             unpacked.string()},
            install.work()) ||
      HashFile(unpacked / "default.xexp") != ORC_UPDATE_XEXP_SHA256) {
    return false;
  }
  translate_root = install.work() / "game";
  std::error_code error;
  fs::create_directories(translate_root, error);
  for (const std::string_view name : orc::kExecutables) {
    const std::string patch = std::string(name) + "p";
    if (!fs::copy_file(game_root / name, translate_root / name, error) ||
        !fs::copy_file(unpacked / patch, translate_root / patch, error)) {
      return false;
    }
  }
  return true;
}

int Prepare(const Install& install, const fs::path& game_root, const fs::path& title_update) {
  Progress(0.01, "Checking your copy");
  if (const std::string problem =
          orc::CheckGameFolder(game_root, ORC_DEFAULT_XEX_SHA256, HashFile);
      !problem.empty()) {
    Say("wrong-input game " + problem);
    return kWrongGame;
  }
  if (install.UpToDate(title_update)) {
    Progress(1, "Already built");
    return kDone;
  }
  std::error_code error;
  fs::create_directories(install.root, error);
  const fs::space_info space = fs::space(install.root, error);
  if (!error && space.available < kNeededBytes) {
    return Fail("Setup needs 6 GB of free space. Free some and run it again.");
  }

  std::ofstream log(install.log(), std::ios::binary | std::ios::trunc);
  if (!log) {
    return Fail("Cannot write to " + install.root.string());
  }
  fs::remove(install.built() / "build.txt", error);
  const fs::path kit = install.kit();
  const fs::path project = install.work() / "project";
  const fs::path build = install.work() / "build";
  fs::remove_all(install.work(), error);
  fs::create_directories(install.work(), error);
  if (error) {
    return Fail("Could not clear the work folder. Close the game and run setup again.");
  }
  IsolateEnvironment(kit);

  // Before the large download, so that a wrong file is reported at once.
  fs::path translate_root = game_root;
  if (!title_update.empty() &&
      !ApplyTitleUpdate(install, log, title_update, game_root, translate_root)) {
    Say("wrong-input update This is not Title Update 3 for this game.");
    return kWrongGame;
  }

  if (!DownloadLibraries(install, log)) {
    return Fail("Downloading Ubuntu's libraries failed. Check your connection and try again. "
                "Details are in setup.log.");
  }

  Progress(0.2, "Translating your copy of the game");
  fs::copy(kit / "source", project, fs::copy_options::recursive, error);
  const std::string manifest = orc::RenderManifest(
      ReadText(project / "config" / "raccoon_manifest.toml.in"),
      ReadText(project / "config" /
               (title_update.empty() ? "addresses_base.toml" : "addresses_tu3.toml")),
      fs::absolute(translate_root));
  if (error || manifest.empty() ||
      !WriteText(project / "raccoon_recompiled_manifest.toml", manifest)) {
    return Fail("The release is incomplete. Download it again.");
  }
  if (!Step(log,
            {(kit / "sdk" / "bin" / "rexglue").string(), "codegen",
             "raccoon_recompiled_manifest.toml"},
            project)) {
    return Fail("Translating the game failed. Details are in setup.log.");
  }

  Progress(0.35, "Preparing to compile");
  const std::string cmake = (kit / "tools" / "cmake" / "bin" / "cmake").string();
  if (!Step(log,
            {cmake, "-S", project.string(), "-B", build.string(), "-G", "Ninja",
             "-DCMAKE_BUILD_TYPE=Release",
             "-DCMAKE_TOOLCHAIN_FILE=" + (project / "toolchain-linux.cmake").string(),
             "-DORC_TOOLS_DIR=" + (kit / "tools").string(),
             "-DORC_SYSROOT=" + install.sysroot().string(),
             "-DCMAKE_PREFIX_PATH=" + (kit / "sdk").string()},
            install.work())) {
    return Fail("Setting up the compiler failed. Details are in setup.log.");
  }

  const unsigned jobs = orc::CompileJobs(
      static_cast<unsigned>(sysconf(_SC_NPROCESSORS_ONLN)), PhysicalMemory());
  if (!Step(log, {cmake, "--build", build.string(), "--parallel", std::to_string(jobs)},
            install.work(), [](const std::string& line) {
              if (const auto share = orc::ParseNinjaProgress(line)) {
                Progress(0.37 + 0.6 * *share, "Compiling the game");
              }
            })) {
    return Fail("Compiling failed. Close other programs and run setup again. Details are in "
                "setup.log.");
  }

  Progress(0.98, "Finishing");
  // The program loads the update from built/update, and must not find an old one there.
  fs::remove_all(install.built() / "update", error);
  bool placed = !error && CopyBuiltGame(install, build);
  if (placed && !title_update.empty()) {
    fs::copy(install.work() / "update", install.built() / "update",
             fs::copy_options::recursive, error);
    placed = !error;
  }
  if (!placed || !WriteText(install.built() / "build.txt",
                            orc::BuildStamp(install.Version(), title_update))) {
    return Fail("Could not put the built game in place. Close the game and run setup again.");
  }
  log.close();
  fs::remove_all(install.work(), error);
  Progress(1, "Done");
  return kDone;
}

// A folder picker, when the desktop has one of the usual two.
fs::path PickGameFolder() {
  for (const char* command :
       {"zenity --file-selection --directory --title='Choose your extracted game folder'",
        "kdialog --getexistingdirectory \"$HOME\""}) {
    FILE* pipe = popen(command, "r");
    if (!pipe) {
      continue;
    }
    std::array<char, 4096> line{};
    const bool read = std::fgets(line.data(), static_cast<int>(line.size()), pipe) != nullptr;
    if (pclose(pipe) == 0 && read) {
      std::string chosen = line.data();
      while (!chosen.empty() && chosen.back() == '\n') {
        chosen.pop_back();
      }
      return chosen;
    }
  }
  return {};
}

bool HostHasNewEnoughLibstdcxx() {
  void* library = dlopen("libstdc++.so.6", RTLD_LAZY | RTLD_LOCAL);
  if (!library) {
    return false;
  }
  // Added by GCC 13, whose C++ library the build links.
  const bool has = dlvsym(library, "_ZSt21ios_base_library_initv", "GLIBCXX_3.4.32") != nullptr;
  dlclose(library);
  return has;
}

}  // namespace

int main(int argc, char** argv) {
  signal(SIGINT, EndChildren);
  signal(SIGTERM, EndChildren);
  signal(SIGHUP, EndChildren);
  Install install = FindInstall();

  bool prepare = false;
  fs::path game_root;
  fs::path chosen_update;
  std::vector<std::string> passed;
  for (int i = 1; i < argc; ++i) {
    const std::string argument = argv[i];
    if (argument == "--prepare") {
      prepare = true;
    } else if (argument.starts_with(kUpdateFlag)) {
      chosen_update = argument.substr(std::string_view(kUpdateFlag).size());
    } else {
      if (argument.starts_with(kGameFlag)) {
        game_root = argument.substr(kGameFlag.size());
      }
      passed.push_back(argument);
    }
  }

  const fs::path title_update = orc::FindTitleUpdate(chosen_update, UpdateFolder(install));
  if (prepare) {
    return game_root.empty() ? Fail("No game folder was given.")
                             : Prepare(install, game_root, title_update);
  }

  std::error_code error;
  fs::create_directories(install.root, error);
  const fs::path remembered = install.root / "game_folder.txt";
  const bool given = !game_root.empty();
  if (!given) {
    game_root = ReadText(remembered);
    if (game_root.empty()) {
      game_root = Env("ORC_GAME_DIR");
    }
    if (game_root.empty()) {
      game_root = PickGameFolder();
    }
  }
  if (game_root.empty()) {
    return Fail("No game folder. Start with --game_data_root=<your extracted game folder>.");
  }
  if (!install.UpToDate(title_update)) {
    // In its own process: the build's tools and settings must not reach the game.
    std::vector<std::string> command = {(install.program / "AppRun").string(), "--prepare",
                                        std::string(kGameFlag) + game_root.string()};
    if (!title_update.empty()) {
      command.push_back(std::string(kUpdateFlag) + title_update.string());
    }
    const int code = Run(command, fs::current_path(error));
    if (code != kDone) {
      return code;
    }
  }
  if (!given) {
    WriteText(remembered, game_root.string());
    passed.push_back(std::string(kGameFlag) + game_root.string());
  }
  // Saves and settings stay outside built/, which a new release replaces.
  setenv("RECOMPLAUNCHER_DATA", (install.root / "user").c_str(), 0);

  std::string libraries = install.built().string();
  if (!HostHasNewEnoughLibstdcxx()) {
    libraries += ":" + (install.built() / "compat").string();
  }
  if (const std::string previous = Env("LD_LIBRARY_PATH"); !previous.empty()) {
    libraries += ":" + previous;
  }
  setenv("LD_LIBRARY_PATH", libraries.c_str(), 1);

  const std::string program = (install.built() / kBuiltProgram).string();
  passed.insert(passed.begin(), program);
  std::vector<char*> arguments;
  for (std::string& argument : passed) {
    arguments.push_back(argument.data());
  }
  arguments.push_back(nullptr);
  execv(program.c_str(), arguments.data());
  return Fail("The built game could not start. Delete the built folder and start again.");
}
