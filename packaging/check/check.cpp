// Uses the SDK headers and libraries the game's own sources use. Run with no arguments it only
// has to load its libraries and exit.

#include <cstdint>  // excrypt_sha2.h uses these types without including them
#include <cstdio>

#include <excrypt_sha2.h>

#include <rex/app/title_app.h>
#include <rex/logging/log_category.h>
#include <rex/platform/process.h>

#include "launcher/game_folder.h"

int main(int argc, char**) {
  EXCRYPT_SHA256_STATE state{};
  ExCryptSha256Init(&state);
  if (argc > 1) {  // Never taken by the check; it makes the linker resolve these.
    rex::ShowMessageBox(rex::MessageType::kError,
                        orc::CheckGameFolder(".", "", [](const auto&) { return std::string(); }));
    REXLOG_INFO("unused");
  }
  std::puts("release check passed");
  return 0;
}
