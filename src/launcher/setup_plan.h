#pragma once

// The decisions of the player-side setup that need nothing but the standard library, so they can
// be tested without Windows, the SDK or any game file.

#include <cstdint>
#include <filesystem>
#include <optional>
#include <string>
#include <string_view>

namespace orc {

// Fills config/raccoon_manifest.toml.in for a game folder. Output paths stay relative to the
// manifest. Returns an empty string if a token is left unresolved.
std::string RenderManifest(std::string_view manifest_template,
                           const std::filesystem::path& game_root);

// Returns the finished share, 0 to 1, from a "[12/386] ..." line that Ninja printed.
std::optional<double> ParseNinjaProgress(std::string_view line);

// Compile jobs to run at once: one per processor thread, but no more than memory can hold.
unsigned CompileJobs(unsigned threads, std::uint64_t memory_bytes);

}  // namespace orc
