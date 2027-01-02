#include "launcher/setup_plan.h"

#include <algorithm>
#include <fstream>
#include <array>
#include <cctype>
#include <charconv>

namespace orc {
namespace {

std::string TomlString(const std::filesystem::path& path) {
  const std::u8string utf8 = path.generic_u8string();
  std::string quoted = "\"";
  for (const char character : std::string(utf8.begin(), utf8.end())) {
    if (character == '"' || character == '\\') {
      quoted += '\\';
    }
    quoted += character;
  }
  return quoted + '"';
}

bool Replace(std::string& text, std::string_view token, std::string_view value) {
  const auto at = text.find(token);
  if (at == std::string::npos) {
    return false;
  }
  text.replace(at, token.size(), value);
  return true;
}

// An Xbox 360 package holding a title update (content type 000B0000) for the US disc this
// project supports (media ID 335F4A76).
bool IsUpdateForThisDisc(const std::filesystem::path& path) {
  std::array<unsigned char, 0x358> header{};
  std::ifstream file(path, std::ios::binary);
  if (!file.read(reinterpret_cast<char*>(header.data()), header.size())) {
    return false;
  }
  const auto word = [&header](std::size_t at) {
    return std::uint32_t{header[at]} << 24 | std::uint32_t{header[at + 1]} << 16 |
           std::uint32_t{header[at + 2]} << 8 | std::uint32_t{header[at + 3]};
  };
  const std::uint32_t magic = word(0);
  return (magic == 0x4C495645 /* LIVE */ || magic == 0x50495253 /* PIRS */ ||
          magic == 0x434F4E20 /* CON */) &&
         word(0x344) == 0x000B0000 && word(0x354) == 0x335F4A76;
}

}  // namespace

std::filesystem::path FindTitleUpdate(const std::filesystem::path& chosen,
                                      const std::filesystem::path& folder) {
  std::error_code error;
  if (!chosen.empty()) {
    return std::filesystem::is_regular_file(chosen, error) ? chosen : std::filesystem::path{};
  }
  std::filesystem::path best;
  std::uintmax_t best_size = 0;
  for (std::filesystem::recursive_directory_iterator it(folder, error), end; !error && it != end;
       it.increment(error)) {
    std::error_code file_error;
    const std::uintmax_t size = it->file_size(file_error);
    if (!file_error && size > best_size && IsUpdateForThisDisc(it->path())) {
      best = it->path();
      best_size = size;
    }
  }
  return best;
}

std::string BuildStamp(const std::string& version, const std::filesystem::path& title_update) {
  if (title_update.empty()) {
    return version;
  }
  std::error_code error;
  const std::u8string name = title_update.filename().u8string();
  return version + "\nupdate " + std::string(name.begin(), name.end()) + " " +
         std::to_string(std::filesystem::file_size(title_update, error));
}

std::string RenderManifest(std::string_view manifest_template, std::string_view addresses,
                           const std::filesystem::path& game_root) {
  // The same side modules and folder names as tools/codegen.py.
  constexpr std::string_view kModules[] = {"EffectJobs", "RenderJobs", "GameJobs", "SkinnyJobs",
                                           "FractureJobs"};
  std::string modules;
  for (const std::string_view name : kModules) {
    const std::string file = std::string(name) + "_sh.xex";
    std::string folder = std::string(name) + "_sh";
    std::transform(folder.begin(), folder.end(), folder.begin(), [](unsigned char character) {
      return static_cast<char>(std::tolower(character));
    });
    modules += "[[modules]]\nfile_path = " + TomlString(game_root / file) +
               "\nguest_path = \"game:/" + file + "\"\nout_directory_path = \"generated/" + folder +
               "\"\n\n";
  }

  std::string manifest(manifest_template);
  // @MODULES@ goes last: the other tokens come before it in the template.
  if (!Replace(manifest, "@GAME_ROOT@", TomlString(game_root)) ||
      !Replace(manifest, "@HOOK_SOURCE@", "\"src\"") ||
      !Replace(manifest, "@ENTRYPOINT@", TomlString(game_root / "default.xex")) ||
      !Replace(manifest, "@OUTPUT_DIRECTORY@", "\"generated/default\"") ||
      !Replace(manifest, "@ADDRESSES@", addresses) ||
      !Replace(manifest, "@MODULES@", modules)) {
    return {};
  }
  return manifest;
}

std::optional<double> ParseNinjaProgress(std::string_view line) {
  if (line.empty() || line.front() != '[') {
    return std::nullopt;
  }
  const char* const end = line.data() + line.size();
  unsigned done = 0;
  unsigned total = 0;
  const auto first = std::from_chars(line.data() + 1, end, done);
  if (first.ec != std::errc{} || first.ptr == end || *first.ptr != '/') {
    return std::nullopt;
  }
  const auto second = std::from_chars(first.ptr + 1, end, total);
  if (second.ec != std::errc{} || second.ptr == end || *second.ptr != ']' || total == 0 ||
      done > total) {
    return std::nullopt;
  }
  return static_cast<double>(done) / total;
}

unsigned CompileJobs(unsigned threads, std::uint64_t memory_bytes) {
  constexpr std::uint64_t kPerJob = 1536ull * 1024 * 1024;
  const auto fit = static_cast<unsigned>(std::min<std::uint64_t>(memory_bytes / kPerJob, 1024));
  return std::max(1u, std::min(threads, fit));
}

}  // namespace orc
