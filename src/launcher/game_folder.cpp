#include "launcher/game_folder.h"

#include <algorithm>
#include <array>
#include <cctype>
#include <initializer_list>
#include <optional>
#include <system_error>
#include <vector>

namespace orc {
namespace {

namespace fs = std::filesystem;

constexpr std::array<std::string_view, 6> kRequiredFiles = {
    "default.xex",       "EffectJobs_sh.xex", "RenderJobs_sh.xex",
    "GameJobs_sh.xex",   "SkinnyJobs_sh.xex", "FractureJobs_sh.xex",
};

struct OverlayEntry {
  std::string_view guest_path;
  // Where an extracted folder is known to keep the file, empty if unknown.
  std::string_view source_path;
  // Words that identify a renamed .xpr texture in UI/Textures/shared, empty if not applicable.
  std::string_view direction;
};

constexpr std::array<OverlayEntry, 8> kOverlayEntries = {{
    {"audio/english(us)/init.bnk", "audio/init.bnk", ""},
    {"audio/english(us)/global.bnk", "audio/global.bnk", ""},
    {"audio/english(us)/music.bnk", "audio/music.bnk", ""},
    {"audio/english(us)/media.bnk", "audio/media.bnk", ""},
    {"dlc/pack1/MapInfo.csv", "", ""},
    {"UI/Textures/shared/controller_xbox_dpaddown_small.xpr", "", "down"},
    {"UI/Textures/shared/controller_xbox_dpadleft_small.xpr", "", "left"},
    {"UI/Textures/shared/controller_xbox_dpadright_small.xpr", "", "right"},
}};

std::string Lower(std::string_view text) {
  std::string out(text);
  std::ranges::transform(out, out.begin(), [](unsigned char c) {
    return static_cast<char>(std::tolower(c));
  });
  return out;
}

// File names are only compared against ASCII names, so other characters may be anything.
std::string LowerName(const fs::path& path) {
  const std::u8string name = path.filename().u8string();
  return Lower(std::string_view(reinterpret_cast<const char*>(name.data()), name.size()));
}

bool IsFile(const fs::path& path) {
  std::error_code error;
  return fs::is_regular_file(path, error);
}

// The one file under root with this name. Several matches are ambiguous and give nothing.
std::optional<fs::path> FindUniqueByName(const std::vector<fs::path>& files,
                                         const std::string& wanted) {
  std::optional<fs::path> found;
  for (const fs::path& file : files) {
    if (LowerName(file) == wanted) {
      if (found) {
        return std::nullopt;
      }
      found = file;
    }
  }
  return found;
}

std::optional<fs::path> FindRenamedTexture(const std::vector<fs::path>& files,
                                           const fs::path& directory, std::string_view direction) {
  std::optional<fs::path> found;
  for (const fs::path& file : files) {
    const std::string name = LowerName(file);
    std::error_code error;
    if (!name.ends_with(".xpr") || !fs::equivalent(file.parent_path(), directory, error)) {
      continue;
    }
    if (name.find("dpad") == std::string::npos || name.find(direction) == std::string::npos) {
      continue;
    }
    if (found) {
      return std::nullopt;
    }
    found = file;
  }
  return found;
}

}  // namespace

std::string CheckGameFolder(const fs::path& game_root, std::string_view expected_sha256,
                            const FileHasher& hash_file) {
  std::error_code error;
  if (!fs::is_directory(game_root, error)) {
    return "That is not a folder. Choose the folder that holds your extracted game files. Disc "
           "images and archives are not supported.";
  }
  for (std::string_view name : kRequiredFiles) {
    if (!IsFile(game_root / name)) {
      return "The folder is missing " + std::string(name) +
             ". Choose the folder that holds your extracted game files, with default.xex directly "
             "inside it.";
    }
  }
  const std::string actual = hash_file(game_root / "default.xex");
  if (actual.empty()) {
    return "default.xex could not be read.";
  }
  if (actual != Lower(expected_sha256)) {
    return "This version of the game is not supported. Only the US Xbox 360 release without a "
           "title update has been tested.\n\nSHA-256 of your default.xex:\n" +
           actual;
  }
  return {};
}

bool PrepareCompatibilityOverlay(const fs::path& game_root, const fs::path& overlay_root) {
  std::error_code error;
  fs::remove_all(overlay_root, error);

  std::vector<const OverlayEntry*> missing;
  for (const OverlayEntry& entry : kOverlayEntries) {
    if (!IsFile(game_root / entry.guest_path)) {
      missing.push_back(&entry);
    }
  }
  if (missing.empty()) {
    return false;
  }

  std::vector<fs::path> files;
  for (fs::recursive_directory_iterator
           it(game_root, fs::directory_options::skip_permission_denied, error),
       end;
       !error && it != end; it.increment(error)) {
    std::error_code file_error;
    if (it->is_regular_file(file_error)) {
      files.push_back(it->path());
    }
  }

  bool copied_any = false;
  for (const OverlayEntry* entry : missing) {
    std::optional<fs::path> source;
    if (!entry->source_path.empty() && IsFile(game_root / entry->source_path)) {
      source = game_root / entry->source_path;
    }
    if (!source) {
      source = FindUniqueByName(files, LowerName(fs::path(entry->guest_path)));
    }
    if (!source && !entry->direction.empty()) {
      source = FindRenamedTexture(files, game_root / "UI/Textures/shared", entry->direction);
    }
    if (!source) {
      continue;
    }
    const fs::path destination = overlay_root / entry->guest_path;
    fs::create_directories(destination.parent_path(), error);
    if (fs::copy_file(*source, destination, fs::copy_options::overwrite_existing, error)) {
      copied_any = true;
    }
  }
  if (!copied_any) {
    fs::remove_all(overlay_root, error);
  }
  return copied_any;
}

}  // namespace orc
