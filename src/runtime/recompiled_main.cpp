#include <array>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <set>
#include <string>
#include <vector>

#include <excrypt_sha2.h>

#include <rex/app/title_app.h>
#include <rex/kernel/title_paths.h>
#include <rex/filesystem/mount.h>
#include <rex/kernel/title_runtime.h>
#include <rex/platform/file.h>
#include <rex/logging/log_category.h>
#include <rex/path_settings.h>
#include <rex/platform/process.h>
#include <rex/settings_registry.h>
#include <rex/setting.h>
#include <rex/ui/dialog.h>
#include <rex/ui/ui_system.h>
#include <rex/xam/content_manager.h>

#include "generated/default/raccoon_recompiled_init.h"
#include "launcher/game_folder.h"

namespace {

std::string HashFile(const std::filesystem::path& path) {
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
  if (file.bad()) {
    return {};
  }
  std::array<uint8_t, 32> digest{};
  ExCryptSha256Final(&state, digest.data(), static_cast<uint32_t>(digest.size()));
  constexpr char kHex[] = "0123456789abcdef";
  std::string text;
  for (uint8_t byte : digest) {
    text += kHex[byte >> 4];
    text += kHex[byte & 15];
  }
  return text;
}

std::string CheckFolder(const std::filesystem::path& folder) {
  return orc::CheckGameFolder(folder, ORC_DEFAULT_XEX_SHA256, HashFile);
}

// The SDK's in-window message box does not appear this early, so use the native one.
void ShowError(const std::string& problem) {
  rex::ShowMessageBox(rex::MessageType::kError, "Raccoon Recompiled\n\n" + problem);
}

// Returns the folder an environment variable names, or an empty path.
#ifdef _WIN32
std::filesystem::path FolderFromEnvironment(const wchar_t* name) {
  const wchar_t* value = _wgetenv(name);
  return value ? std::filesystem::path(value) : std::filesystem::path();
}
#define ORC_ENV_NAME(name) L##name
#else
std::filesystem::path FolderFromEnvironment(const char* name) {
  const char* value = std::getenv(name);
  return value ? std::filesystem::path(value) : std::filesystem::path();
}
#define ORC_ENV_NAME(name) name
#endif

// The remembered folder is stored as one line of UTF-8.
std::filesystem::path ReadRememberedFolder(const std::filesystem::path& file) {
  std::ifstream stream(file, std::ios::binary);
  std::string line;
  if (!std::getline(stream, line)) {
    return {};
  }
  return std::filesystem::path(std::u8string(line.begin(), line.end()));
}

void RememberFolder(const std::filesystem::path& file, const std::filesystem::path& folder) {
  std::error_code error;
  std::filesystem::create_directories(file.parent_path(), error);
  const std::u8string text = folder.u8string();
  std::ofstream(file, std::ios::binary) << std::string(text.begin(), text.end()) << '\n';
}

// Xbox 360 content packages start with one of these signatures.
bool IsContentPackage(const std::filesystem::path& path) {
  std::ifstream file(path, std::ios::binary);
  std::array<char, 4> magic{};
  if (!file.read(magic.data(), magic.size())) {
    return false;
  }
  const std::string text(magic.data(), magic.size());
  return text == "LIVE" || text == "PIRS" || text == "CON ";
}

// The packages in the add-on folder, then the ones picked one by one in RecompLauncher, which
// packaging/recomplauncher/recomplauncher.json passes as ORC_DLC_FILE_1 and up.
std::vector<std::filesystem::path> FindAddOns(const std::filesystem::path& folder) {
  std::vector<std::filesystem::path> found;
  std::error_code error;
  std::filesystem::recursive_directory_iterator it(folder, error);
  for (; !error && it != std::filesystem::recursive_directory_iterator(); it.increment(error)) {
    std::error_code type_error;
    if (it->is_regular_file(type_error)) {
      found.push_back(it->path());
    }
  }
  constexpr int kPickedFiles = 16;
  for (int i = 1; i <= kPickedFiles; ++i) {
    const std::string name = "ORC_DLC_FILE_" + std::to_string(i);
#ifdef _WIN32
    const std::wstring wide(name.begin(), name.end());
    std::filesystem::path picked = FolderFromEnvironment(wide.c_str());
#else
    std::filesystem::path picked = FolderFromEnvironment(name.c_str());
#endif
    if (!picked.empty()) {
      found.push_back(std::move(picked));
    }
  }
  return found;
}

// Registers the player's own add-on packages. Each is used where it is, not unpacked: unpacked
// paths can pass Windows' 260 character limit, and a second copy wastes gigabytes. Registering
// again at every start follows a moved file, and a package that is gone is dropped. Only the
// SDK's record is removed, never the player's file.
// third_party/rexglue-sdk/include/rex/xam/content_manager.h (InstallOptions::extract).
void InstallAddOns(rex::xam::IContentManager& content, const std::filesystem::path& folder) {
  std::set<std::string> found;
  int failed = 0;
  for (const auto& path : FindAddOns(folder)) {
    const std::u8string name = path.filename().u8string();
    const std::string key(name.begin(), name.end());
    if (found.contains(key) || !IsContentPackage(path)) {
      continue;
    }
    rex::xam::InstallOptions options;
    options.extract = false;
    if (auto result = content.InstallContent(path, options); result) {
      found.insert(key);
    } else {
      ++failed;
      REXLOG_WARN("Add-on package not installed: {}", result.error().message);
    }
  }
  int removed = 0;
  for (const auto& package : content.ListInstalledPackages()) {
    if (package.in_place && !found.contains(package.data.GetFileName()) &&
        content.DeleteContent(0, package.data)) {
      ++removed;
    }
  }
  REXLOG_INFO("Add-on packages: {} ready, {} failed, {} removed", found.size(), failed, removed);
}

}  // namespace

class RaccoonRecompiledApp : public rex::app::TitleApp {
 public:
  RaccoonRecompiledApp() : TitleApp("raccoon_recompiled", GetRecompiledModule()) {}

 protected:
  // The title writes through pages the XEX marks as code/read-only data, so those
  // pages must load writable. SDK setting (default false):
  // third_party/rexglue-sdk/include/rex/kernel/runtime_settings.h
  // third_party/rexglue-sdk/src/kernel/xex_module.cpp (kXEXSectionCode path).
  // Environment/command line still override this title-layer default.
  rex::Result<void> OnConfigure(rex::SettingsRegistry& settings) override {
    if (auto result =
            settings.SetText(rex::SettingLayer::kTitle, "runtime.writable_code_segments", "true");
        !result) {
      return result;
    }
    // XAM dialogs otherwise wait for Live/profile prompts that an offline build cannot satisfy.
    if (auto result = settings.SetText(rex::SettingLayer::kTitle, "kernel.headless", "true");
        !result) {
      return result;
    }

    // The SDK leaves an idle cursor on screen by default, which sits over the game
    // for controller players. Moving the mouse brings it back.
    // third_party/rexglue-sdk/include/rex/ui/ui_system.h (cursor_timeout).
    if (auto result = settings.SetText(rex::SettingLayer::kTitle, "ui.cursor_timeout", "2");
        !result) {
      return result;
    }

    // The title decides what to draw from render results it reads on the CPU; without
    // readback, models disappear at a distance. "full" avoids the moving blocks that the
    // one-frame-late modes draw, and the size limit (patches/0030) skips large targets.
    // Both stay overridable from the environment, command line and settings overlay.
    if (auto result =
            settings.SetText(rex::SettingLayer::kTitle, "gpu.xenos.readback_resolve", "full");
        !result) {
      return result;
    }
    if (auto result = settings.SetText(rex::SettingLayer::kTitle,
                                       "gpu.xenos.readback_resolve_max_kb", "64");
        !result) {
      return result;
    }

    // RecompLauncher keeps saves and caches in the folder it names, so updates leave them alone.
    // Without it they stay in user/ beside the program.
    if (const auto data = FolderFromEnvironment(ORC_ENV_NAME("RECOMPLAUNCHER_DATA"));
        !data.empty()) {
      const std::u8string text = data.u8string();
      if (auto result = settings.SetText(rex::SettingLayer::kTitle, "app.user_root",
                                         std::string(text.begin(), text.end()));
          !result) {
        return result;
      }
    }

    return rex::Ok();
  }

  // Runs with the window open and before the title loads. Picks the game folder from
  // --game_data_root (launchers pass it), then ORC_GAME_DIR, then the folder chosen last time,
  // and otherwise asks the player.
  rex::Result<void> OnInit() override {
    auto& paths = GetTitleRuntime().GetTitlePaths();
    const std::filesystem::path user_root = REX_PATHS().user_root.Get();
    const std::filesystem::path remembered = user_root / "game_folder.txt";

    std::filesystem::path folder = paths.game_root.Get();
    const bool given = !folder.empty();
    if (!given) {
      folder = FolderFromEnvironment(ORC_ENV_NAME("ORC_GAME_DIR"));
    }
    if (!folder.empty()) {
      // A folder named explicitly is never silently swapped for another one.
      if (const std::string problem = CheckFolder(folder); !problem.empty()) {
        ShowError(problem);
        return rex::Err(rex::ErrorCategory::kConfig, problem);
      }
    } else {
      folder = ReadRememberedFolder(remembered);
      if (folder.empty() || !CheckFolder(folder).empty()) {
        folder = AskForGameFolder();
        if (folder.empty()) {
          RequestShutdown();
          return rex::Ok();
        }
        RememberFolder(remembered, folder);
      }
    }
    if (!given) {
      if (auto set = paths.game_root.Set(rex::SettingLayer::kTitle, folder); !set) {
        return set;
      }
    }

    if (paths.game_vfs_overlay.Get().empty()) {
      const std::filesystem::path overlay = user_root / "vfs_compat_overlay";
      if (orc::PrepareCompatibilityOverlay(folder, overlay)) {
        if (auto set = paths.game_vfs_overlay.Set(rex::SettingLayer::kTitle, overlay); !set) {
          return set;
        }
      }
    }
    // Setup puts the player's unpacked title update here. Its patches sit beside the game's
    // executables only in the overlay, and its data files are read from update:. Code built
    // without it refuses the patched executables, and the reverse, before the game starts.
    // third_party/rexglue-sdk/include/rex/kernel/title_runtime.h (SetVFSOverlays).
    const std::filesystem::path update = rex::platform::GetExecutableFolder() / "update";
    if (std::filesystem::exists(update / "default.xexp")) {
      if (auto set = GetTitleRuntime().SetVFSOverlays({rex::filesystem::MountSource{update, {}}});
          !set) {
        return set;
      }
      if (auto set = paths.update_root.Set(rex::SettingLayer::kTitle, update); !set) {
        return set;
      }
      REXLOG_INFO("Title update folder in use");
    }
    return rex::Ok();
  }

  rex::Result<void> OnTitleLaunch(rex::kernel::TitleRuntime& runtime) override {
    REXLOG_INFO("Raccoon Recompiled title loaded; starting guest title");
    std::filesystem::path add_ons = FolderFromEnvironment(ORC_ENV_NAME("ORC_DLC_DIR"));
    if (add_ons.empty()) {
      // Made up front so players can find where their packages go.
      add_ons = REX_PATHS().user_root.Get() / "dlc";
      std::error_code error;
      std::filesystem::create_directories(add_ons, error);
    }
    const std::u8string shown = add_ons.u8string();
    REXLOG_INFO("Add-on package folder: {}", std::string(shown.begin(), shown.end()));
    InstallAddOns(runtime.GetContentManager(), add_ons);
    return rex::Ok();
  }

 private:
  // Returns an empty path when the player cancels.
  std::filesystem::path AskForGameFolder() {
    rex::ui::FileDialogConfig dialog;
    dialog.mode = rex::ui::FileDialogConfig::Mode::kOpenFolder;
    dialog.title = "Choose the folder with your extracted game files";
    while (true) {
      const auto chosen = GetUI().ShowFileDialog(dialog);
      if (!chosen || chosen->empty()) {
        return {};
      }
      const std::string problem = CheckFolder(chosen->front());
      if (problem.empty()) {
        return chosen->front();
      }
      ShowError(problem);
      dialog.default_location = chosen->front();
    }
  }
};

REX_TITLE_APP(RaccoonRecompiledApp)
