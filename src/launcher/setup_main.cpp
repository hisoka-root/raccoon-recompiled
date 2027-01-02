// The program players start. It builds the game from the player's own copy, which is why the
// release holds no game code, and then runs it. RecompLauncher calls it with --prepare; started
// by hand it asks for what it needs.
//
// Everything it writes stays in its own folder: built/ (the game), cache/ (Microsoft's
// libraries), work/ (removed after a build), user/ (saves) and setup.log.

#include <windows.h>

#include <bcrypt.h>
#include <shobjidl.h>

#include <array>
#include <cstdio>
#include <cwchar>
#include <filesystem>
#include <fstream>
#include <functional>
#include <string>
#include <vector>

#include "launcher/game_folder.h"
#include "launcher/setup_plan.h"

namespace fs = std::filesystem;

namespace {

constexpr wchar_t kTitle[] = L"Raccoon Recompiled";
constexpr wchar_t kBuiltProgram[] = L"raccoon_recompiled.exe";
constexpr wchar_t kLicenseFlag[] = L"--accept-microsoft-license";
constexpr std::wstring_view kGameFlag = L"--game_data_root=";
constexpr std::wstring_view kUpdateFlag = L"--title-update=";
constexpr char kLicenseUrl[] = "https://visualstudio.microsoft.com/license-terms/";
// Pinned, so every player builds with the versions the release was tested with.
constexpr wchar_t kCrtVersion[] = L"14.44.17.14";
constexpr wchar_t kSdkVersion[] = L"10.0.26100";
constexpr std::uint64_t kNeededBytes = 4ull * 1024 * 1024 * 1024;

std::string Utf8(const std::wstring& text) {
  if (text.empty()) {
    return {};
  }
  const int size = WideCharToMultiByte(CP_UTF8, 0, text.data(), static_cast<int>(text.size()),
                                       nullptr, 0, nullptr, nullptr);
  std::string bytes(static_cast<size_t>(size), '\0');
  WideCharToMultiByte(CP_UTF8, 0, text.data(), static_cast<int>(text.size()), bytes.data(), size,
                      nullptr, nullptr);
  return bytes;
}

std::wstring Wide(const std::string& bytes) {
  if (bytes.empty()) {
    return {};
  }
  const int size = MultiByteToWideChar(CP_UTF8, 0, bytes.data(), static_cast<int>(bytes.size()),
                                       nullptr, 0);
  std::wstring text(static_cast<size_t>(size), L'\0');
  MultiByteToWideChar(CP_UTF8, 0, bytes.data(), static_cast<int>(bytes.size()), text.data(), size);
  return text;
}

void Say(const std::string& line) {
  std::fputs((line + "\n").c_str(), stdout);
  std::fflush(stdout);
}

void Progress(double share, const std::string& what) {
  std::array<char, 32> number{};
  std::snprintf(number.data(), number.size(), "progress %.3f ", share);
  Say(number.data() + what);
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
  BCRYPT_HASH_HANDLE hash = nullptr;
  if (!file || BCryptCreateHash(BCRYPT_SHA256_ALG_HANDLE, &hash, nullptr, 0, nullptr, 0, 0) != 0) {
    return {};
  }
  std::vector<char> buffer(1 << 20);
  while (file.read(buffer.data(), static_cast<std::streamsize>(buffer.size())) ||
         file.gcount() > 0) {
    BCryptHashData(hash, reinterpret_cast<PUCHAR>(buffer.data()),
                   static_cast<ULONG>(file.gcount()), 0);
  }
  std::array<unsigned char, 32> digest{};
  const bool ok =
      BCryptFinishHash(hash, digest.data(), static_cast<ULONG>(digest.size()), 0) == 0;
  BCryptDestroyHash(hash);
  if (!ok || file.bad()) {
    return {};
  }
  constexpr char kHex[] = "0123456789abcdef";
  std::string text;
  for (const unsigned char byte : digest) {
    text += kHex[byte >> 4];
    text += kHex[byte & 15];
  }
  return text;
}

// Quotes one argument the way the Microsoft C runtime splits a command line.
std::wstring Quote(const std::wstring& argument) {
  if (!argument.empty() && argument.find_first_of(L" \t\"") == std::wstring::npos) {
    return argument;
  }
  std::wstring quoted = L"\"";
  size_t slashes = 0;
  for (const wchar_t character : argument) {
    if (character == L'\\') {
      ++slashes;
      continue;
    }
    quoted.append(character == L'"' ? slashes * 2 + 1 : slashes, L'\\');
    slashes = 0;
    quoted += character;
  }
  quoted.append(slashes * 2, L'\\');
  return quoted + L"\"";
}

// Ends every program started here when this one ends, so cancelling leaves nothing running.
HANDLE ChildJob() {
  static const HANDLE job = [] {
    const HANDLE handle = CreateJobObjectW(nullptr, nullptr);
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits{};
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    SetInformationJobObject(handle, JobObjectExtendedLimitInformation, &limits, sizeof(limits));
    return handle;
  }();
  return job;
}

// Runs a program and returns its exit code, or -1 if it could not start. With on_line set, its
// output is read line by line instead of going to this program's output.
int Run(const std::vector<std::wstring>& command, const fs::path& folder,
        const std::function<void(const std::string&)>& on_line = {}) {
  std::wstring line;
  for (const std::wstring& argument : command) {
    line += (line.empty() ? L"" : L" ") + Quote(argument);
  }

  STARTUPINFOW startup{};
  startup.cb = sizeof(startup);
  HANDLE read_end = nullptr;
  HANDLE write_end = nullptr;
  if (on_line) {
    SECURITY_ATTRIBUTES inherit{sizeof(inherit), nullptr, TRUE};
    if (!CreatePipe(&read_end, &write_end, &inherit, 0)) {
      return -1;
    }
    SetHandleInformation(read_end, HANDLE_FLAG_INHERIT, 0);
    startup.dwFlags = STARTF_USESTDHANDLES;
    startup.hStdOutput = write_end;
    startup.hStdError = write_end;
  }

  PROCESS_INFORMATION process{};
  const DWORD flags = CREATE_SUSPENDED | (on_line ? CREATE_NO_WINDOW : 0);
  const BOOL started =
      CreateProcessW(command.front().c_str(), line.data(), nullptr, nullptr, on_line ? TRUE : FALSE,
                     flags, nullptr, folder.c_str(), &startup, &process);
  if (write_end) {
    CloseHandle(write_end);
  }
  if (!started) {
    if (read_end) {
      CloseHandle(read_end);
    }
    return -1;
  }
  AssignProcessToJobObject(ChildJob(), process.hProcess);
  ResumeThread(process.hThread);

  if (read_end) {
    std::string pending;
    std::array<char, 4096> chunk{};
    DWORD count = 0;
    while (ReadFile(read_end, chunk.data(), static_cast<DWORD>(chunk.size()), &count, nullptr) &&
           count > 0) {
      pending.append(chunk.data(), count);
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
    CloseHandle(read_end);
  }

  WaitForSingleObject(process.hProcess, INFINITE);
  DWORD code = 1;
  GetExitCodeProcess(process.hProcess, &code);
  CloseHandle(process.hThread);
  CloseHandle(process.hProcess);
  return static_cast<int>(code);
}

// The build sees the release's own tools and Windows, not whatever else this PC has.
void IsolateEnvironment(const fs::path& kit, const fs::path& libraries) {
  std::array<wchar_t, MAX_PATH> windows{};
  GetWindowsDirectoryW(windows.data(), static_cast<UINT>(windows.size()));
  const std::wstring path = (kit / "tools" / "llvm" / "bin").native() + L";" +
                            (kit / "tools" / "cmake" / "bin").native() + L";" +
                            (kit / "tools" / "ninja").native() + L";" +
                            (kit / "runtime").native() + L";" + windows.data() +
                            L"\\System32;" + windows.data();
  SetEnvironmentVariableW(L"PATH", path.c_str());
  for (const wchar_t* name : {L"INCLUDE", L"LIB", L"LIBPATH", L"CL", L"_CL_", L"LINK", L"_LINK_",
                              L"CC", L"CXX", L"CFLAGS", L"CXXFLAGS", L"LDFLAGS", L"CPATH",
                              L"CMAKE_PREFIX_PATH", L"CMAKE_GENERATOR", L"CMAKE_TOOLCHAIN_FILE"}) {
    SetEnvironmentVariableW(name, nullptr);
  }
  // With LIB unset the linker searches for an installed Visual Studio, so a PC that has one would
  // build from different libraries than a PC without.
  SetEnvironmentVariableW(L"LIB", libraries.c_str());
}

struct Install {
  fs::path root;
  fs::path kit() const { return root / "build-kit"; }
  fs::path built() const { return root / "built"; }
  fs::path work() const { return root / "work"; }
  fs::path libraries() const { return root / "cache" / "microsoft"; }
  fs::path log() const { return root / "setup.log"; }

  std::string Version() const { return ReadText(kit() / "version.txt"); }
  bool UpToDate(const fs::path& title_update) const {
    std::error_code error;
    return fs::is_regular_file(built() / kBuiltProgram, error) && !Version().empty() &&
           ReadText(built() / "build.txt") == orc::BuildStamp(Version(), title_update);
  }
};

enum ExitCode { kDone = 0, kFailed = 1, kWrongGame = 3, kNoLicense = 4 };

// Only the reason is printed: compiler messages can quote the translated game, and the launcher
// offers the last lines for pasting to us.
int Fail(const std::string& reason) {
  Say(reason);
  return kFailed;
}

// Runs one build tool, keeping its output in setup.log.
bool Step(std::ofstream& log, const std::vector<std::wstring>& command, const fs::path& folder,
          const std::function<void(const std::string&)>& watch = {}) {
  log << "\n> " << Utf8(command.front()) << std::endl;
  const int code = Run(command, folder, [&](const std::string& line) {
    log << line << '\n';
    if (watch) {
      watch(line);
    }
  });
  log << "exit code " << code << std::endl;
  return code == 0;
}

bool DownloadLibraries(const Install& install, std::ofstream& log) {
  const fs::path libraries = install.libraries();
  const fs::path marker = libraries / "complete.txt";
  const std::string versions = Utf8(std::wstring(kCrtVersion) + L" " + kSdkVersion);
  if (ReadText(marker) == versions) {
    return true;
  }
  std::error_code error;
  fs::remove_all(libraries, error);
  Progress(0.05, "Downloading Microsoft's C++ and Windows libraries (about 600 MB)");
  const fs::path downloads = install.work() / "downloads";
  return Step(log,
              {(install.kit() / "tools" / "xwin" / "xwin.exe").native(), L"--accept-license",
               L"--http-retry", L"3", L"--manifest-version", L"17", L"--crt-version", kCrtVersion,
               L"--sdk-version", kSdkVersion, L"--cache-dir", downloads.native(), L"splat",
               L"--disable-symlinks", L"--use-winsysroot-style", L"--preserve-ms-arch-notation",
               L"--output", libraries.native()},
              install.work()) &&
         WriteText(marker, versions);
}

bool CopyBuiltGame(const Install& install, const fs::path& build) {
  std::error_code error;
  fs::create_directories(install.built(), error);
  const auto copy = [&](const fs::path& source) {
    std::error_code failed;
    fs::copy_file(source, install.built() / source.filename(),
                  fs::copy_options::overwrite_existing, failed);
    return !failed;
  };
  bool copied = true;
  for (const auto& entry : fs::directory_iterator(build, error)) {
    const fs::path extension = entry.path().extension();
    if (extension == ".exe" || extension == ".dll") {
      copied = copy(entry.path()) && copied;
    }
  }
  if (error) {
    return false;
  }
  for (const auto& entry : fs::directory_iterator(install.kit() / "runtime", error)) {
    copied = copy(entry.path()) && copied;
  }
  return copied && !error;
}

// Where a player who starts the program by hand, or from a launcher, can put the update package.
fs::path UpdateFolder(const Install& install) {
  std::array<wchar_t, 32768> data{};
  const DWORD size = GetEnvironmentVariableW(L"RECOMPLAUNCHER_DATA", data.data(),
                                             static_cast<DWORD>(data.size()));
  return (size > 0 && size < data.size() ? fs::path(data.data()) : install.root / "user") /
         "update";
}

// Unpacks the update into the work folder and puts the executables the game is translated from,
// with their patches, into one folder. The player's files are only read.
bool ApplyTitleUpdate(const Install& install, std::ofstream& log, const fs::path& package,
                      const fs::path& game_root, fs::path& translate_root) {
  const fs::path unpacked = install.work() / "update";
  if (!Step(log,
            {(install.kit() / "sdk" / "bin" / "rexglue.exe").native(), L"vfs", L"dump",
             package.native(), unpacked.native()},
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

int Prepare(const Install& install, const fs::path& game_root, const fs::path& title_update,
            bool license_accepted) {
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
  if (!fs::exists(install.libraries() / "complete.txt", error) && !license_accepted) {
    Say("The build needs Microsoft's C++ and Windows libraries. Accept their license to "
        "download them: " +
        std::string(kLicenseUrl));
    return kNoLicense;
  }
  ULARGE_INTEGER free_bytes{};
  if (GetDiskFreeSpaceExW(install.root.c_str(), &free_bytes, nullptr, nullptr) &&
      free_bytes.QuadPart < kNeededBytes) {
    return Fail("Setup needs 4 GB of free space on the game's drive. Free some and run it again.");
  }

  std::ofstream log(install.log(), std::ios::binary | std::ios::trunc);
  if (!log) {
    return Fail("Cannot write in the game's folder. Move it out of Program Files and try again.");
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
  IsolateEnvironment(kit, install.libraries());

  // Before the large download, so that a wrong file is reported at once.
  fs::path translate_root = game_root;
  if (!title_update.empty() &&
      !ApplyTitleUpdate(install, log, title_update, game_root, translate_root)) {
    Say("wrong-input update This is not Title Update 3 for this game.");
    return kWrongGame;
  }

  if (!DownloadLibraries(install, log)) {
    return Fail("Downloading Microsoft's libraries failed. Check your connection and try again. "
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
            {(kit / "sdk" / "bin" / "rexglue.exe").native(), L"codegen",
             L"raccoon_recompiled_manifest.toml"},
            project)) {
    return Fail("Translating the game failed. Details are in setup.log.");
  }

  Progress(0.35, "Preparing to compile");
  const std::wstring cmake = (kit / "tools" / "cmake" / "bin" / "cmake.exe").native();
  if (!Step(log,
            {cmake, L"-S", project.native(), L"-B", build.native(), L"-G", L"Ninja",
             L"-DCMAKE_BUILD_TYPE=Release",
             L"-DCMAKE_TOOLCHAIN_FILE=" + (project / "toolchain.cmake").generic_wstring(),
             L"-DORC_TOOLS_DIR=" + (kit / "tools").generic_wstring(),
             L"-DORC_MS_ROOT=" + install.libraries().generic_wstring(),
             L"-DCMAKE_PREFIX_PATH=" + (kit / "sdk").generic_wstring()},
            install.work())) {
    return Fail("Setting up the compiler failed. Details are in setup.log.");
  }

  SYSTEM_INFO system{};
  GetSystemInfo(&system);
  MEMORYSTATUSEX memory{};
  memory.dwLength = sizeof(memory);
  GlobalMemoryStatusEx(&memory);
  const unsigned jobs = orc::CompileJobs(system.dwNumberOfProcessors, memory.ullTotalPhys);
  if (!Step(log,
            {cmake, L"--build", build.native(), L"--parallel", std::to_wstring(jobs)},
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

fs::path PickGameFolder() {
  fs::path chosen;
  if (FAILED(CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED))) {
    return chosen;
  }
  IFileOpenDialog* dialog = nullptr;
  if (SUCCEEDED(CoCreateInstance(CLSID_FileOpenDialog, nullptr, CLSCTX_INPROC_SERVER,
                                 IID_PPV_ARGS(&dialog)))) {
    dialog->SetOptions(FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM);
    dialog->SetTitle(L"Choose the folder with your extracted game files");
    IShellItem* item = nullptr;
    if (SUCCEEDED(dialog->Show(nullptr)) && SUCCEEDED(dialog->GetResult(&item))) {
      PWSTR path = nullptr;
      if (SUCCEEDED(item->GetDisplayName(SIGDN_FILESYSPATH, &path))) {
        chosen = path;
        CoTaskMemFree(path);
      }
      item->Release();
    }
    dialog->Release();
  }
  CoUninitialize();
  return chosen;
}

void Tell(const std::string& message, UINT icon) {
  MessageBoxW(nullptr, Wide(message).c_str(), kTitle, MB_OK | icon);
}

// Started by hand before the game exists: ask for the folder and the license, then build in a
// console window.
bool SetUpByHand(const Install& install, fs::path& game_root, const fs::path& title_update) {
  while (game_root.empty() ||
         !orc::CheckGameFolder(game_root, ORC_DEFAULT_XEX_SHA256, HashFile).empty()) {
    if (!game_root.empty()) {
      Tell(orc::CheckGameFolder(game_root, ORC_DEFAULT_XEX_SHA256, HashFile), MB_ICONERROR);
    }
    game_root = PickGameFolder();
    if (game_root.empty()) {
      return false;
    }
  }
  bool accepted = false;
  std::error_code error;
  if (!fs::exists(install.libraries() / "complete.txt", error)) {
    const std::wstring question =
        L"The game is built on your PC from your own copy. This takes a few minutes and about "
        L"4 GB of space.\n\nIt downloads Microsoft's C++ and Windows libraries, under Microsoft's "
        L"license terms:\n" +
        Wide(kLicenseUrl) + L"\n\nDo you accept those terms?";
    if (MessageBoxW(nullptr, question.c_str(), kTitle, MB_YESNO | MB_ICONQUESTION) != IDYES) {
      return false;
    }
    accepted = true;
  }
  FILE* console = nullptr;
  if (AllocConsole()) {
    freopen_s(&console, "CONOUT$", "w", stdout);
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleTitleW(L"Raccoon Recompiled setup");
  }
  const int code = Prepare(install, game_root, title_update, accepted);
  if (code != kDone) {
    Tell("Setup did not finish. See setup.log in the game's folder.", MB_ICONERROR);
  }
  FreeConsole();
  return code == kDone;
}

}  // namespace

int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int) {
  std::array<wchar_t, 32768> own_path{};
  GetModuleFileNameW(nullptr, own_path.data(), static_cast<DWORD>(own_path.size()));
  const Install install{fs::path(own_path.data()).parent_path()};

  int count = 0;
  wchar_t** raw = CommandLineToArgvW(GetCommandLineW(), &count);
  bool prepare = false;
  bool license_accepted = false;
  fs::path game_root;
  fs::path chosen_update;
  std::vector<std::wstring> passed;
  for (int i = 1; i < count; ++i) {
    const std::wstring argument = raw[i];
    if (argument == L"--prepare") {
      prepare = true;
    } else if (argument == kLicenseFlag) {
      license_accepted = true;
    } else if (argument.starts_with(kUpdateFlag)) {
      chosen_update = argument.substr(kUpdateFlag.size());
    } else {
      if (argument.starts_with(kGameFlag)) {
        game_root = argument.substr(kGameFlag.size());
      }
      passed.push_back(argument);
    }
  }
  LocalFree(raw);
  const fs::path title_update = orc::FindTitleUpdate(chosen_update, UpdateFolder(install));

  if (prepare) {
    return game_root.empty() ? Fail("No game folder was given.")
                             : Prepare(install, game_root, title_update, license_accepted);
  }

  const fs::path remembered = install.root / "game_folder.txt";
  const bool given = !game_root.empty();
  if (!given) {
    game_root = fs::path(Wide(ReadText(remembered)));
  }
  if (!install.UpToDate(title_update) && !SetUpByHand(install, game_root, title_update)) {
    return kFailed;
  }
  if (!given && !game_root.empty()) {
    WriteText(remembered, Utf8(game_root.native()));
    passed.push_back(std::wstring(kGameFlag) + game_root.native());
  }
  // Saves and settings stay outside built/, which a new release replaces.
  if (GetEnvironmentVariableW(L"RECOMPLAUNCHER_DATA", nullptr, 0) == 0) {
    SetEnvironmentVariableW(L"RECOMPLAUNCHER_DATA", (install.root / "user").c_str());
  }
  passed.insert(passed.begin(), (install.built() / kBuiltProgram).native());
  const int code = Run(passed, install.built());
  if (code == -1) {
    Tell("The built game could not start. Delete the built folder and start again.", MB_ICONERROR);
    return kFailed;
  }
  return code;
}
