#include <cstdio>
#include <string>

#include "launcher/setup_plan.h"

namespace {

int failures = 0;

void Check(bool passed, const char* what) {
  if (!passed) {
    std::printf("FAILED: %s\n", what);
    ++failures;
  }
}

}  // namespace

int main() {
  const std::string manifest = orc::RenderManifest(
      "game_root = @GAME_ROOT@\nhook_sources = [@HOOK_SOURCE@]\nfile_path = @ENTRYPOINT@\n"
      "out_directory_path = @OUTPUT_DIRECTORY@\n@MODULES@",
      "D:/My Games/ORC");
  Check(manifest.find("game_root = \"D:/My Games/ORC\"") != std::string::npos, "game root");
  Check(manifest.find("file_path = \"D:/My Games/ORC/default.xex\"") != std::string::npos,
        "entry point");
  Check(manifest.find("file_path = \"D:/My Games/ORC/EffectJobs_sh.xex\"\n"
                      "guest_path = \"game:/EffectJobs_sh.xex\"\n"
                      "out_directory_path = \"generated/effectjobs_sh\"") != std::string::npos,
        "side module");
  Check(manifest.find('@') == std::string::npos, "no token left");
  Check(orc::RenderManifest("@GAME_ROOT@", "D:/ORC").empty(), "missing token is an error");

  Check(orc::ParseNinjaProgress("[1/4] Building") == 0.25, "ninja progress");
  Check(!orc::ParseNinjaProgress("warning [1/4]"), "not a progress line");
  Check(!orc::ParseNinjaProgress("[5/4] x"), "more done than total");
  Check(!orc::ParseNinjaProgress("[/4] x"), "no number");

  constexpr std::uint64_t kGiB = 1024ull * 1024 * 1024;
  Check(orc::CompileJobs(20, 48 * kGiB) == 20, "jobs follow threads");
  Check(orc::CompileJobs(16, 8 * kGiB) == 5, "jobs follow memory");
  Check(orc::CompileJobs(4, kGiB) == 1, "at least one job");

  return failures == 0 ? 0 : 1;
}
