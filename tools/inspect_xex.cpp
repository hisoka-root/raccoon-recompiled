#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <memory>
#include <span>
#include <string>
#include <system_error>
#include <vector>

#include "filesystem/xex_image.h"

namespace {

std::string game_directory() {
#ifdef _WIN32
  char* raw_value = nullptr;
  std::size_t value_size = 0;
  const auto status = _dupenv_s(&raw_value, &value_size, "ORC_GAME_DIR");
  std::unique_ptr<char, decltype(&std::free)> value(raw_value, &std::free);
  if (status != 0 || value == nullptr) {
    return {};
  }
  return value.get();
#else
  const char* value = std::getenv("ORC_GAME_DIR");
  return value == nullptr ? std::string{} : std::string{value};
#endif
}

}  // namespace

int main() {
  const std::string game_dir = game_directory();
  if (game_dir.empty()) {
    std::cerr << "ORC_GAME_DIR is unset.\n";
    return 2;
  }

  const std::filesystem::path xex_path = std::filesystem::path(game_dir) / "default.xex";
  std::error_code filesystem_error;
  if (!std::filesystem::is_regular_file(xex_path, filesystem_error) || filesystem_error) {
    std::cerr << "default.xex is missing or inaccessible.\n";
    return 1;
  }

  std::ifstream input(xex_path, std::ios::binary);
  if (!input) {
    std::cerr << "Could not open default.xex.\n";
    return 1;
  }

  input.seekg(0, std::ios::end);
  const std::streamoff file_size = input.tellg();
  if (file_size < 0 || file_size > std::numeric_limits<std::streamsize>::max()) {
    std::cerr << "Could not determine default.xex size.\n";
    return 1;
  }

  std::vector<rex::u8> file_bytes(static_cast<std::size_t>(file_size));
  input.seekg(0, std::ios::beg);
  if (!input.read(reinterpret_cast<char*>(file_bytes.data()),
                  static_cast<std::streamsize>(file_bytes.size()))) {
    std::cerr << "Could not read default.xex.\n";
    return 1;
  }

  const auto image = rex::filesystem::XEXImage::Parse(
      std::span<const rex::u8>(file_bytes.data(), file_bytes.size()));
  if (!image) {
    std::cerr << "The SDK could not parse default.xex metadata.\n";
    return 1;
  }

  const auto imports = image->GetImports();
  std::size_t total_imports = 0;
  for (const auto& library : imports) {
    std::cout << library.name << '\t' << library.records.size() << '\n';
    total_imports += library.records.size();
  }
  std::cout << "libraries\t" << imports.size() << '\n';
  std::cout << "imports\t" << total_imports << '\n';
  return 0;
}
