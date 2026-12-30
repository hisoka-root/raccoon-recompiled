#include "launcher/setup_plan.h"

#include <algorithm>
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

}  // namespace

std::string RenderManifest(std::string_view manifest_template,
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
