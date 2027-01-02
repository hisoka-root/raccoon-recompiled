#pragma once

// The decisions of the player-side setup that need nothing but the standard library, so they can
// be tested without Windows, the SDK or any game file.

#include <cstdint>
#include <filesystem>
#include <optional>
#include <string>
#include <string_view>

namespace orc {

// Fills config/raccoon_manifest.toml.in for a game folder, with the guest addresses of one of the
// config/addresses_*.toml files. Output paths stay relative to the manifest. Returns an empty
// string if a token is left unresolved.
std::string RenderManifest(std::string_view manifest_template, std::string_view addresses,
                           const std::filesystem::path& game_root);

// The executables the code is translated from, and beside which a title update puts its patches.
inline constexpr std::string_view kExecutables[] = {
    "default.xex",       "EffectJobs_sh.xex",   "RenderJobs_sh.xex",
    "GameJobs_sh.xex",   "SkinnyJobs_sh.xex",   "FractureJobs_sh.xex"};

// The title update package to build with: `chosen` if the player named a file, otherwise the
// largest update package for this game's disc in `folder`. Empty when there is none. Only the
// package header is read; setup checks the contents after unpacking.
std::filesystem::path FindTitleUpdate(const std::filesystem::path& chosen,
                                      const std::filesystem::path& folder);

// What build.txt holds: the release, and the update package the game was built with.
std::string BuildStamp(const std::string& version, const std::filesystem::path& title_update);

// Returns the finished share, 0 to 1, from a "[12/386] ..." line that Ninja printed.
std::optional<double> ParseNinjaProgress(std::string_view line);

// Compile jobs to run at once: one per processor thread, but no more than memory can hold.
unsigned CompileJobs(unsigned threads, std::uint64_t memory_bytes);

}  // namespace orc
