#include <rex/app/title_app.h>
#include <rex/logging/log_category.h>
#include <rex/settings_registry.h>
#include <rex/setting.h>

#include "generated/default/raccoon_recompiled_init.h"

class RaccoonRecompiledApp : public rex::app::TitleApp {
 public:
  RaccoonRecompiledApp() : TitleApp("raccoon_recompiled", GetRecompiledModule()) {}

 protected:
  // The title writes through pages the XEX marks as code/read-only data, so those
  // pages must load writable. SDK setting (default false):
  // third_party/rexglue-sdk/include/rex/kernel/runtime_settings.h
  // third_party/rexglue-sdk/src/kernel/xex_module.cpp (kXEXSectionCode path).
  // Environment/command line still override this title-layer default.
  rex::Result<void> OnConfigure(rex::SettingsRegistry& settings) override {
    if (auto result =
            settings.SetText(rex::SettingLayer::kTitle, "runtime.writable_code_segments", "true");
        !result) {
      return result;
    }
    // XAM dialogs otherwise wait for Live/profile prompts that an offline build cannot satisfy.
    if (auto result = settings.SetText(rex::SettingLayer::kTitle, "kernel.headless", "true");
        !result) {
      return result;
    }

    // The SDK leaves an idle cursor on screen by default, which sits over the game
    // for controller players. Moving the mouse brings it back.
    // third_party/rexglue-sdk/include/rex/ui/ui_system.h (cursor_timeout).
    if (auto result = settings.SetText(rex::SettingLayer::kTitle, "ui.cursor_timeout", "2");
        !result) {
      return result;
    }

    // The title decides what to draw from render results it reads on the CPU; without
    // readback, models disappear at a distance. "full" avoids the moving blocks that the
    // one-frame-late modes draw, and the size limit (patches/0030) skips large targets.
    // Both stay overridable from the environment, command line and settings overlay.
    if (auto result =
            settings.SetText(rex::SettingLayer::kTitle, "gpu.xenos.readback_resolve", "full");
        !result) {
      return result;
    }
    if (auto result = settings.SetText(rex::SettingLayer::kTitle,
                                       "gpu.xenos.readback_resolve_max_kb", "512");
        !result) {
      return result;
    }

    return rex::Ok();
  }

  rex::Result<void> OnTitleLaunch(rex::kernel::TitleRuntime&) override {
    REXLOG_INFO("Raccoon Recompiled title loaded; starting guest title");
    return rex::Ok();
  }
};

REX_TITLE_APP(RaccoonRecompiledApp)
