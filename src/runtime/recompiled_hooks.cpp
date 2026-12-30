#include "generated/default/raccoon_recompiled_funcs.h"

#include <rex/ppc/hook.h>

namespace {

// Keep an offline-only build out of the unavailable Xbox Live/GFWL path.
rex::u32 OfflineXamUserIsOnlineEnabled([[maybe_unused]] rex::u32 user_index) {
  return 0;
}

}  // namespace

REX_EXPORT(__imp__XamUserIsOnlineEnabled, OfflineXamUserIsOnlineEnabled)

// Keep XNet initialization deterministic without making a Live service available.
REX_EXPORT_STUB_RETURN(__imp__NetDll_XNetStartupEx, 0)
