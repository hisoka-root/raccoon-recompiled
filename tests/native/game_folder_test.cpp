// Uses made-up files only.
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <string>

#include "launcher/game_folder.h"

namespace fs = std::filesystem;

namespace {

int failures = 0;

void Expect(bool condition, const char* what) {
  if (!condition) {
    std::fprintf(stderr, "FAILED: %s\n", what);
    ++failures;
  }
}

void Touch(const fs::path& path, const std::string& text = "fixture") {
  fs::create_directories(path.parent_path());
  std::ofstream(path, std::ios::binary) << text;
}

}  // namespace

int main() {
  const fs::path work = fs::temp_directory_path() / "orc_game_folder_test";
  fs::remove_all(work);
  const fs::path game = work / "game";
  const fs::path overlay = work / "overlay";
  const auto good = [](const fs::path&) { return std::string("abc"); };
  const auto other = [](const fs::path&) { return std::string("def"); };
  const auto unreadable = [](const fs::path&) { return std::string(); };

  Expect(!orc::CheckGameFolder(game, "abc", good).empty(), "missing folder is rejected");
  Touch(game / "default.xex");
  Expect(orc::CheckGameFolder(game, "abc", good).find("EffectJobs_sh.xex") != std::string::npos,
         "missing side module is named");
  for (const char* name : {"EffectJobs_sh.xex", "RenderJobs_sh.xex", "GameJobs_sh.xex",
                           "SkinnyJobs_sh.xex", "FractureJobs_sh.xex"}) {
    Touch(game / name);
  }
  Expect(orc::CheckGameFolder(game, "ABC", good).empty(), "expected hash is accepted");
  Expect(orc::CheckGameFolder(game, "abc", other).find("def") != std::string::npos,
         "unknown build reports its hash");
  Expect(!orc::CheckGameFolder(game, "abc", unreadable).empty(), "unreadable file is rejected");

  Expect(!orc::PrepareCompatibilityOverlay(game, overlay), "nothing to copy");
  Expect(!fs::exists(overlay), "no empty overlay is left");

  Touch(game / "audio/init.bnk", "known location");
  Touch(game / "somewhere/MapInfo.csv");
  Touch(game / "UI/Textures/shared/pad_dpad_left.xpr");
  Touch(game / "a/global.bnk");
  Touch(game / "b/global.bnk");
  Touch(overlay / "stale.txt");
  Expect(orc::PrepareCompatibilityOverlay(game, overlay), "files are copied");
  Expect(fs::exists(overlay / "audio/english(us)/init.bnk"), "known source is used");
  Expect(fs::exists(overlay / "dlc/pack1/MapInfo.csv"), "unique name is found");
  Expect(fs::exists(overlay / "UI/Textures/shared/controller_xbox_dpadleft_small.xpr"),
         "renamed texture is found");
  Expect(!fs::exists(overlay / "audio/english(us)/global.bnk"), "ambiguous name is skipped");
  Expect(!fs::exists(overlay / "stale.txt"), "old overlay is removed");

  fs::remove_all(work);
  return failures == 0 ? 0 : 1;
}
