#pragma once

// Checks the player's extracted game folder and prepares it for launch. Depends only on the
// standard library, so it can be tested without the SDK or any game file.

#include <filesystem>
#include <functional>
#include <string>
#include <string_view>

namespace orc {

// Returns the lower-case hexadecimal SHA-256 of a file, or an empty string if it cannot be read.
using FileHasher = std::function<std::string(const std::filesystem::path&)>;

// Returns an empty string when the folder can be launched, otherwise a message for the player.
// The files are only read, never changed.
std::string CheckGameFolder(const std::filesystem::path& game_root, std::string_view expected_sha256,
                            const FileHasher& hash_file);

// The title looks for some files at paths where an extracted folder does not have them. Copies
// those into overlay_root, which is deleted and rebuilt, to be laid over the game folder.
// Returns false when nothing needed copying.
bool PrepareCompatibilityOverlay(const std::filesystem::path& game_root,
                                 const std::filesystem::path& overlay_root);

}  // namespace orc
