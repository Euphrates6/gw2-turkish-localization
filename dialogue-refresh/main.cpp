// GW2 Turkish Localization - Dialogue Refresh Addon (dialogue_refresh.dll)
// Re-triggers GW2's native CodedText formatting on newly spawned NPC speech bubbles
// and NPC chatlog entries synchronously inside each owner widget's own message handler.
// No extra windows, no pre-translated DB, no WndProc polling, and no GetFrameById calls.

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <psapi.h>
#include <array>
#include <atomic>
#include <cstdint>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>
#include "../font-injector/addon/Nexus.h"

#pragma comment(lib, "psapi.lib")

#define ADDON_NAME        "GW2 TR Dialogue Refresh"
#define ADDON_AUTHOR      "GW2-TR"
#define ADDON_DESCRIPTION "Refreshes NPC speech bubbles and chatbox lines in-place once async Turkish translation completes."
#define ADDON_SIGNATURE   0x44524546 // 'DREF'

static AddonAPI_t* g_Api = nullptr;
static std::atomic<bool> g_Unloading{false};
static std::atomic<int> g_ActiveCallbacks{0};
static std::atomic<uint64_t> g_NextGen{1};
static thread_local bool t_InReapply = false;

struct CallbackGuard {
    bool active;
    CallbackGuard() : active(!g_Unloading.load(std::memory_order_acquire)) {
        if (active) g_ActiveCallbacks.fetch_add(1, std::memory_order_acq_rel);
    }
    ~CallbackGuard() {
        if (active) g_ActiveCallbacks.fetch_sub(1, std::memory_order_acq_rel);
    }
};

struct ReapplyGuard {
    bool prev;
    ReapplyGuard() : prev(t_InReapply) { t_InReapply = true; }
    ~ReapplyGuard() { t_InReapply = prev; }
};

static bool IsReadable(const void* ptr, size_t size) {
    if (!ptr || reinterpret_cast<uintptr_t>(ptr) < 0x10000) return false;
    uintptr_t start = reinterpret_cast<uintptr_t>(ptr);
    uintptr_t end = start + size;
    if (end < start) return false;

    uintptr_t cur = start;
    while (cur < end) {
        MEMORY_BASIC_INFORMATION mbi{};
        if (VirtualQuery(reinterpret_cast<const void*>(cur), &mbi, sizeof(mbi)) == 0) return false;
        if (mbi.State != MEM_COMMIT) return false;
        if (mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) return false;
        DWORD low = mbi.Protect & 0xFF;
        if (low != PAGE_READONLY && low != PAGE_READWRITE && low != PAGE_WRITECOPY &&
            low != PAGE_EXECUTE_READ && low != PAGE_EXECUTE_READWRITE && low != PAGE_EXECUTE_WRITECOPY) {
            return false;
        }
        uintptr_t regionEnd = reinterpret_cast<uintptr_t>(mbi.BaseAddress) + mbi.RegionSize;
        if (regionEnd <= cur) return false;
        cur = regionEnd;
    }
    return true;
}

static bool IsExecutable(const void* ptr, size_t size = 16) {
    if (!ptr || reinterpret_cast<uintptr_t>(ptr) < 0x10000) return false;
    MEMORY_BASIC_INFORMATION mbi{};
    if (VirtualQuery(ptr, &mbi, sizeof(mbi)) == 0) return false;
    if (mbi.State != MEM_COMMIT) return false;
    if (mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) return false;
    DWORD low = mbi.Protect & 0xFF;
    if (low != PAGE_EXECUTE && low != PAGE_EXECUTE_READ &&
        low != PAGE_EXECUTE_READWRITE && low != PAGE_EXECUTE_WRITECOPY) {
        return false;
    }
    uintptr_t start = reinterpret_cast<uintptr_t>(ptr);
    uintptr_t regionEnd = reinterpret_cast<uintptr_t>(mbi.BaseAddress) + mbi.RegionSize;
    return (start + size) <= regionEnd;
}

static bool SafeReadWideString(const wchar_t* w, std::wstring& out, size_t maxChars = 1024) {
    out.clear();
    if (!IsReadable(w, sizeof(wchar_t))) return false;
    out.reserve(128);
    for (size_t i = 0; i < maxChars; ++i) {
        if (!IsReadable(w + i, sizeof(wchar_t))) {
            out.clear();
            return false;
        }
        wchar_t ch = w[i];
        if (ch == 0) return !out.empty();
        out.push_back(ch);
    }
    return !out.empty();
}

static void* GetOwnerFromMsg(void* msg) {
    if (!IsReadable(msg, 0x10)) return nullptr;
    void* const* slot = *reinterpret_cast<void* const* const*>(reinterpret_cast<const uint8_t*>(msg) + 0x08);
    if (!IsReadable(slot, sizeof(void*))) return nullptr;
    return *slot;
}

static uintptr_t FindUniquePattern(uintptr_t start, size_t len, const uint8_t* pat, const char* mask, size_t patLen) {
    if (!start || len < patLen) return 0;
    const uint8_t* base = reinterpret_cast<const uint8_t*>(start);
    uintptr_t found = 0;
    for (size_t i = 0; i + patLen <= len; ++i) {
        bool ok = true;
        for (size_t j = 0; j < patLen; ++j) {
            if (mask[j] == 'x' && base[i + j] != pat[j]) {
                ok = false;
                break;
            }
        }
        if (ok) {
            if (found != 0) return 0; // Ambiguous (>1 match) -> fail closed
            found = start + i;
        }
    }
    return found;
}

static bool GetTextSection(uintptr_t& outStart, size_t& outSize) {
    HMODULE hExe = GetModuleHandleW(nullptr);
    if (!hExe) return false;
    MODULEINFO mi{};
    if (!K32GetModuleInformation(GetCurrentProcess(), hExe, &mi, sizeof(mi))) return false;
    auto* dos = reinterpret_cast<IMAGE_DOS_HEADER*>(hExe);
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return false;
    auto* nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(reinterpret_cast<uint8_t*>(hExe) + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE) return false;
    auto* sec = IMAGE_FIRST_SECTION(nt);
    uintptr_t base = reinterpret_cast<uintptr_t>(hExe);
    uintptr_t modEnd = base + mi.SizeOfImage;
    for (WORD i = 0; i < nt->FileHeader.NumberOfSections; ++i) {
        if (memcmp(sec[i].Name, ".text", 5) == 0) {
            uintptr_t s = base + sec[i].VirtualAddress;
            size_t sz = sec[i].Misc.VirtualSize;
            if (s >= base && s + sz <= modEnd) {
                outStart = s;
                outSize = sz;
                return true;
            }
        }
    }
    return false;
}

using FnWidgetHandler = int64_t(__fastcall*)(void* msg, void* params, void* extra);
using FnBubbleSetData = void(__fastcall*)(void* bubble, void* bubbleData);
using FnChatEntrySetMsg = void(__fastcall*)(void* entry, void* chatMsg);
using FnGetChildFrame = uint32_t(__fastcall*)(uint32_t frameId, uint32_t idx);
using FnIsFrameValid = uint32_t(__fastcall*)(uint32_t frameId);
using FnSetFrameCodedText = void(__fastcall*)(uint32_t frameId, const wchar_t* codedText);

static FnWidgetHandler g_OrigBubbleHandler = nullptr;
static FnBubbleSetData g_OrigBubbleSetData = nullptr;
static FnChatEntrySetMsg g_OrigChatEntrySetMsg = nullptr;
static FnWidgetHandler g_OrigChatEntryHandler = nullptr;

static FnGetChildFrame g_GetChildFrame = nullptr;
static FnIsFrameValid g_IsFrameValid = nullptr;
static FnSetFrameCodedText g_SetFrameCodedText = nullptr;

static std::vector<void*> g_HookedTargets;

static bool InstallHook(uintptr_t addr, void* detour, void** orig) {
    if (!addr || !IsExecutable(reinterpret_cast<void*>(addr))) return false;
    if (g_Api->MinHook_Create(reinterpret_cast<void*>(addr), detour, orig) != MH_OK) return false;
    if (g_Api->MinHook_Enable(reinterpret_cast<void*>(addr)) != MH_OK) {
        g_Api->MinHook_Remove(reinterpret_cast<void*>(addr));
        *orig = nullptr;
        return false;
    }
    g_HookedTargets.push_back(reinterpret_cast<void*>(addr));
    return true;
}

static void RollbackHooks(const std::vector<void*>& targets) {
    for (void* t : targets) {
        if (g_Api && g_Api->MinHook_Disable) g_Api->MinHook_Disable(t);
        if (g_Api && g_Api->MinHook_Remove) g_Api->MinHook_Remove(t);
    }
}

struct PendingBubble {
    void* ownerPtr;
    uint64_t gen;
    uint64_t createdMs;
    uint32_t initialChildId;
    int stage;
    std::wstring codedText;
};

struct PendingChatEntry {
    void* ownerPtr;
    uint64_t gen;
    uint64_t createdMs;
    int stage;
    std::array<uint8_t, 0x40> msgBuf;
};

static constexpr size_t MAX_PENDING = 128;
static constexpr uint64_t MAX_AGE_MS = 4500;
static constexpr uint64_t kRetryStagesMs[] = {250, 800, 1800, 3200};
static constexpr int kRetryStageCount = static_cast<int>(sizeof(kRetryStagesMs) / sizeof(kRetryStagesMs[0]));

static std::mutex g_PendingMtx;
static std::vector<PendingBubble> g_PendingBubbles;
static std::vector<PendingChatEntry> g_PendingChats;

static void InvalidateBubbleOwner(void* ownerPtr) {
    if (!ownerPtr) return;
    std::lock_guard<std::mutex> lk(g_PendingMtx);
    for (auto it = g_PendingBubbles.begin(); it != g_PendingBubbles.end();) {
        if (it->ownerPtr == ownerPtr) it = g_PendingBubbles.erase(it);
        else ++it;
    }
}

static void InvalidateChatOwner(void* ownerPtr) {
    if (!ownerPtr) return;
    std::lock_guard<std::mutex> lk(g_PendingMtx);
    for (auto it = g_PendingChats.begin(); it != g_PendingChats.end();) {
        if (it->ownerPtr == ownerPtr) it = g_PendingChats.erase(it);
        else ++it;
    }
}

static bool IsBubbleGenCurrent(void* ownerPtr, uint64_t expectedGen) {
    std::lock_guard<std::mutex> lk(g_PendingMtx);
    for (const auto& item : g_PendingBubbles) {
        if (item.ownerPtr == ownerPtr && item.gen == expectedGen) return true;
    }
    return false;
}

static bool IsChatGenCurrent(void* ownerPtr, uint64_t expectedGen) {
    std::lock_guard<std::mutex> lk(g_PendingMtx);
    for (const auto& item : g_PendingChats) {
        if (item.ownerPtr == ownerPtr && item.gen == expectedGen) return true;
    }
    return false;
}

static void __fastcall Hook_BubbleSetData(void* bubble, void* bubbleData) {
    CallbackGuard cb;
    InvalidateBubbleOwner(bubble);
    if (!g_OrigBubbleSetData) return;
    g_OrigBubbleSetData(bubble, bubbleData);
    if (!cb.active || g_Unloading.load(std::memory_order_acquire) || t_InReapply) return;

    if (!IsReadable(bubble, 0x20) || !IsReadable(bubbleData, 0x28)) return;
    const wchar_t* coded = *reinterpret_cast<const wchar_t* const*>(reinterpret_cast<const uint8_t*>(bubbleData) + 0x18);

    std::wstring codedCopy;
    if (!SafeReadWideString(coded, codedCopy) || codedCopy.empty()) return;

    uint32_t frameId = *reinterpret_cast<const uint32_t*>(reinterpret_cast<const uint8_t*>(bubble) + 0x18);
    uint32_t initialChildId = (frameId != 0 && g_IsFrameValid && g_GetChildFrame && g_IsFrameValid(frameId))
        ? g_GetChildFrame(frameId, 0) : 0;

    uint64_t gen = g_NextGen.fetch_add(1, std::memory_order_relaxed);
    std::lock_guard<std::mutex> lk(g_PendingMtx);
    if (g_PendingBubbles.size() >= MAX_PENDING) g_PendingBubbles.erase(g_PendingBubbles.begin());
    g_PendingBubbles.push_back(PendingBubble{
        bubble, gen, GetTickCount64(), initialChildId, 0, std::move(codedCopy)
    });
}

static void __fastcall Hook_ChatEntrySetMsg(void* entry, void* chatMsg) {
    CallbackGuard cb;
    if (!t_InReapply) InvalidateChatOwner(entry);
    if (!g_OrigChatEntrySetMsg) return;
    g_OrigChatEntrySetMsg(entry, chatMsg);
    if (!cb.active || g_Unloading.load(std::memory_order_acquire) || t_InReapply) return;

    if (!IsReadable(entry, 0x20) || !IsReadable(chatMsg, 0x40)) return;
    uint32_t f0 = *reinterpret_cast<const uint32_t*>(reinterpret_cast<const uint8_t*>(chatMsg) + 0x00);
    uint32_t ch = *reinterpret_cast<const uint32_t*>(reinterpret_cast<const uint8_t*>(chatMsg) + 0x04);
    if (f0 != 0 || ch != 0) return; // Strictly NPC Say/Dialogue only

    const wchar_t* coded = *reinterpret_cast<const wchar_t* const*>(reinterpret_cast<const uint8_t*>(chatMsg) + 0x10);
    std::wstring codedCopy;
    if (!SafeReadWideString(coded, codedCopy) || codedCopy.empty()) return;

    PendingChatEntry item{};
    item.ownerPtr = entry;
    item.gen = g_NextGen.fetch_add(1, std::memory_order_relaxed);
    item.createdMs = GetTickCount64();
    item.stage = 0;
    memcpy(item.msgBuf.data(), chatMsg, item.msgBuf.size());

    std::lock_guard<std::mutex> lk(g_PendingMtx);
    if (g_PendingChats.size() >= MAX_PENDING) g_PendingChats.erase(g_PendingChats.begin());
    g_PendingChats.push_back(std::move(item));
}

static int64_t __fastcall Hook_BubbleHandler(void* msg, void* params, void* extra) {
    CallbackGuard cb;
    uint32_t msgId = IsReadable(msg, 0x10)
        ? *reinterpret_cast<const uint32_t*>(reinterpret_cast<const uint8_t*>(msg) + 0x04)
        : 0;
    void* owner = GetOwnerFromMsg(msg);

    // Invalidate BEFORE calling original destroy handler so nothing races teardown.
    if (msgId == 14) {
        InvalidateBubbleOwner(owner);
    }

    int64_t ret = g_OrigBubbleHandler ? g_OrigBubbleHandler(msg, params, extra) : 0;
    if (!cb.active || g_Unloading.load(std::memory_order_acquire) || t_InReapply) return ret;
    if (msgId == 14 || msgId == 4 || msgId == 5 || !owner ||
        !g_IsFrameValid || !g_GetChildFrame || !g_SetFrameCodedText) {
        return ret;
    }

    uint64_t now = GetTickCount64();
    std::wstring textToApply;
    uint64_t expectedGen = 0;
    uint32_t expectedChildId = 0;
    {
        std::lock_guard<std::mutex> lk(g_PendingMtx);
        for (auto it = g_PendingBubbles.begin(); it != g_PendingBubbles.end();) {
            uint64_t elapsed = now - it->createdMs;
            if (elapsed > MAX_AGE_MS) {
                it = g_PendingBubbles.erase(it);
                continue;
            }
            if (it->ownerPtr == owner) {
                if (it->stage < kRetryStageCount && elapsed >= kRetryStagesMs[it->stage]) {
                    while (it->stage < kRetryStageCount && elapsed >= kRetryStagesMs[it->stage]) {
                        ++it->stage;
                    }
                    expectedGen = it->gen;
                    expectedChildId = it->initialChildId;
                    textToApply = it->codedText;
                    // Keep codedText alive until EM_DESTROY or TTL in case SetFrameCodedText stores pointer.
                }
                break;
            }
            ++it;
        }
    }

    if (expectedGen == 0) return ret;
    if (!IsReadable(owner, 0x20)) return ret;
    uint32_t frameId = *reinterpret_cast<const uint32_t*>(reinterpret_cast<const uint8_t*>(owner) + 0x18);
    if (frameId == 0 || !g_IsFrameValid(frameId)) return ret;
    uint32_t childId = g_GetChildFrame(frameId, 0);
    if (childId == 0 || !g_IsFrameValid(childId)) return ret;
    if (expectedChildId != 0 && childId != expectedChildId) return ret;
    if (!IsBubbleGenCurrent(owner, expectedGen)) return ret;

    // Toggle coded buffer via L" " so CtlText (0x14104bea0) does not short-circuit on identical UTF-16 input.
    ReapplyGuard guard;
    g_SetFrameCodedText(childId, L" ");
    g_SetFrameCodedText(childId, textToApply.c_str());
    return ret;
}

static int64_t __fastcall Hook_ChatEntryHandler(void* msg, void* params, void* extra) {
    CallbackGuard cb;
    uint32_t msgId = IsReadable(msg, 0x10)
        ? *reinterpret_cast<const uint32_t*>(reinterpret_cast<const uint8_t*>(msg) + 0x04)
        : 0;
    void* owner = GetOwnerFromMsg(msg);

    if (msgId == 14) {
        InvalidateChatOwner(owner);
    }

    int64_t ret = g_OrigChatEntryHandler ? g_OrigChatEntryHandler(msg, params, extra) : 0;
    if (!cb.active || g_Unloading.load(std::memory_order_acquire) || t_InReapply) return ret;
    if (msgId == 14 || msgId == 4 || msgId == 5 || !owner ||
        !g_IsFrameValid || !g_OrigChatEntrySetMsg) {
        return ret;
    }

    uint64_t now = GetTickCount64();
    std::array<uint8_t, 0x40> msgCopy{};
    uint64_t expectedGen = 0;
    {
        std::lock_guard<std::mutex> lk(g_PendingMtx);
        for (auto it = g_PendingChats.begin(); it != g_PendingChats.end();) {
            uint64_t elapsed = now - it->createdMs;
            if (elapsed > MAX_AGE_MS) {
                it = g_PendingChats.erase(it);
                continue;
            }
            if (it->ownerPtr == owner) {
                if (it->stage < kRetryStageCount && elapsed >= kRetryStagesMs[it->stage]) {
                    while (it->stage < kRetryStageCount && elapsed >= kRetryStagesMs[it->stage]) {
                        ++it->stage;
                    }
                    expectedGen = it->gen;
                    msgCopy = it->msgBuf;
                }
                break;
            }
            ++it;
        }
    }

    if (expectedGen == 0) return ret;
    if (!IsReadable(owner, 0x20)) return ret;
    uint32_t frameId = *reinterpret_cast<const uint32_t*>(reinterpret_cast<const uint8_t*>(owner) + 0x18);
    if (frameId == 0 || !g_IsFrameValid(frameId)) return ret;
    if (!IsChatGenCurrent(owner, expectedGen)) return ret;

    // Re-invoking ChatEntrySetMsg with the saved msgBuf re-triggers GW2's CodedText decode so text_translator supplies the cached Turkish string.
    ReapplyGuard guard;
    g_OrigChatEntrySetMsg(owner, msgCopy.data());
    return ret;
}

static void AddonLoad(AddonAPI_t* aApi) {
    if (!g_HookedTargets.empty()) return;
    g_Api = aApi;
    g_Unloading.store(false, std::memory_order_release);

    auto logMsg = [](ELogLevel lvl, const char* msg) {
        if (g_Api && g_Api->Log) g_Api->Log(lvl, "DialogueRefresh", msg);
    };

    uintptr_t textStart = 0;
    size_t textSize = 0;
    if (!GetTextSection(textStart, textSize)) {
        logMsg(LOGL_CRITICAL, "ERROR: Failed to locate .text section.");
        return;
    }

    static const uint8_t patGetChildFrame[] = {
        0x40,0x53,0x48,0x83,0xec,0x20,0x8b,0xda,0x85,0xc9,0x74,0x07,0xe8,0,0,0,0,0xeb,0x05,0xe8,0,0,0,0,
        0x48,0x8d,0x48,0x60,0x8b,0xd3,0xe8,0,0,0,0,0x48,0x85,0xc0,0x74,0x0c,0x8b,0x80,0x70,0x02,0x00,0x00
    };
    static const char maskGetChildFrame[] = "xxxxxxxxxxxxx????xx????xxxxxxx????xxxxxxxxxxxx";
    static_assert(sizeof(maskGetChildFrame) - 1 == sizeof(patGetChildFrame));

    static const uint8_t patIsFrameValid[] = {
        0x48,0x83,0xec,0x28,0x3b,0x0d,0,0,0,0,0x73,0x2e,0x48,0x8b,0x05,0,0,0,0,
        0x8b,0xd1,0x48,0x83,0x3c,0xd0,0x00,0x74,0x1e,0x8b,0xd1,0x48,0x8d,0x0d,0,0,0,0,
        0xe8,0,0,0,0,0x48,0x83,0xf8,0xff,0x74,0x0a,0xb8,0x01,0x00,0x00,0x00
    };
    static const char maskIsFrameValid[] = "xxxxxx????xxxxx????xxxxxxxxxxxxxx????x????xxxxxxxxxxx";
    static_assert(sizeof(maskIsFrameValid) - 1 == sizeof(patIsFrameValid));

    static const uint8_t patSetFrameCodedText[] = {
        0x48,0x89,0x5c,0x24,0x08,0x57,0x48,0x83,0xec,0x20,0x48,0x8b,0xda,0x8b,0xf9,0x48,0x85,0xd2,0x75,0x19,
        0x41,0xb8,0x5b,0x0b,0x00,0x00,0x48,0x8d,0x15,0,0,0,0,0x48,0x8d,0x0d,0,0,0,0,0xe8,0,0,0,0,
        0x45,0x33,0xc9,0x4c,0x8b,0xc3,0xba,0x5d,0x00,0x00,0x00
    };
    static const char maskSetFrameCodedText[] = "xxxxxxxxxxxxxxxxxxxxxxxxxxxxx????xxx????x????xxxxxxxxxxx";
    static_assert(sizeof(maskSetFrameCodedText) - 1 == sizeof(patSetFrameCodedText));

    static const uint8_t patBubbleHandler[] = {
        0x48,0x89,0x5c,0x24,0x18,0x55,0x56,0x57,0x41,0x54,0x41,0x56,0x48,0x83,0xec,0x70,
        0x8b,0x41,0x04,0x4d,0x8b,0xe0,0xff,0xc8,0x0f,0x29,0x74,0x24,0x60,0x4c,0x8b,0xf2,
        0x48,0x8b,0xf1,0x83,0xf8,0x4a,0x0f,0x87,0,0,0,0,0x48,0x8d,0x0d,0,0,0,0,
        0x0f,0xb6,0x84,0x01,0,0,0,0,0x44,0x8b,0x8c,0x81,0,0,0,0,0x4c,0x03,0xc9,0x41,0xff,0xe1,
        0x48,0x8b,0xce,0xe8,0,0,0,0,0x49,0x8b,0xd6,0x48,0x8b,0xc8,0xe8,0,0,0,0,0xe9
    };
    static const char maskBubbleHandler[] = "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx????xxx????xxxx????xxxx????xxxxxxxxxx????xxxxxxx????x";
    static_assert(sizeof(maskBubbleHandler) - 1 == sizeof(patBubbleHandler));

    static const uint8_t patBubbleSetData[] = {
        0x48,0x89,0x5c,0x24,0x08,0x48,0x89,0x74,0x24,0x10,0x57,0x48,0x83,0xec,0x20,
        0xf3,0x0f,0x10,0x4a,0x24,0x48,0x8b,0xf2,0xf3,0x0f,0x5c,0x0d,0,0,0,0,
        0x48,0x8b,0xd9,0xf3,0x0f,0x5c,0x0d,0,0,0,0,0xf3,0x0f,0x11,0x49,0x64,
        0xf3,0x0f,0x11,0x49,0x60,0x48,0x81,0xc1,0x88,0x00,0x00,0x00,0x48,0x8b,0x12,0xe8
    };
    static const char maskBubbleSetData[] = "xxxxxxxxxxxxxxxxxxxxxxxxxxx????xxxxxxx????xxxxxxxxxxxxxxxxxxxxx";
    static_assert(sizeof(maskBubbleSetData) - 1 == sizeof(patBubbleSetData));

    static const uint8_t patChatEntryHandlerIn[] = {
        0x48,0x89,0x5c,0x24,0x10,0x48,0x89,0x6c,0x24,0x18,0x56,0x57,0x41,0x56,0x48,0x83,0xec,0x50,
        0x8b,0x41,0x04,0x49,0x8b,0xe8,0xff,0xc8,0x4c,0x8b,0xf2,0x48,0x8b,0xf1,0x83,0xf8,0x4a,
        0x0f,0x87,0,0,0,0,0x48,0x8d,0x0d,0,0,0,0,0x0f,0xb6,0x84,0x01,0,0,0,0,
        0x44,0x8b,0x84,0x81,0,0,0,0,0x4c,0x03,0xc1,0x41,0xff,0xe0,0x48,0x8b,0xce,0xe8,0,0,0,0,
        0x48,0x8b,0xd8,0xe8,0,0,0,0,0x48,0x8b,0xc8,0x0f,0x57,0xd2,0x48,0x2b,0x4b,0x58
    };
    static const char maskChatEntryHandlerIn[] = "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx????xxx????xxxx????xxxx????xxxxxxxxxx????xxxx????xxxxxxxxxx";
    static_assert(sizeof(maskChatEntryHandlerIn) - 1 == sizeof(patChatEntryHandlerIn));

    static const uint8_t patChatEntrySetMsg[] = {
        0x40,0x53,0x55,0x56,0x57,0x41,0x54,0x41,0x56,0x41,0x57,0x48,0x83,0xec,0x20,
        0x48,0x8b,0xda,0x48,0x8b,0xf1,0x8b,0x49,0x18,0x33,0xd2,0xe8,0,0,0,0,
        0x8b,0xe8,0xe8,0,0,0,0,0x48,0x8b,0xc8,0x4c,0x8b,0x00,0x41,0xff,0x90,0x20,0x02,0x00,0x00
    };
    static const char maskChatEntrySetMsg[] = "xxxxxxxxxxxxxxxxxxxxxxxxxxx????xxx????xxxxxxxxxxxxx";
    static_assert(sizeof(maskChatEntrySetMsg) - 1 == sizeof(patChatEntrySetMsg));

    uintptr_t aGetChild = FindUniquePattern(textStart, textSize, patGetChildFrame, maskGetChildFrame, sizeof(patGetChildFrame));
    uintptr_t aIsValid = FindUniquePattern(textStart, textSize, patIsFrameValid, maskIsFrameValid, sizeof(patIsFrameValid));
    if (!aGetChild || !aIsValid ||
        !IsExecutable(reinterpret_cast<void*>(aGetChild)) ||
        !IsExecutable(reinterpret_cast<void*>(aIsValid))) {
        logMsg(LOGL_CRITICAL, "Unsupported game build: core frame helpers not uniquely matched. Addon disabled.");
        return;
    }
    g_GetChildFrame = reinterpret_cast<FnGetChildFrame>(aGetChild);
    g_IsFrameValid = reinterpret_cast<FnIsFrameValid>(aIsValid);

    bool bubbleOk = false;
    uintptr_t aSetCoded = FindUniquePattern(textStart, textSize, patSetFrameCodedText, maskSetFrameCodedText, sizeof(patSetFrameCodedText));
    uintptr_t aBubbleH = FindUniquePattern(textStart, textSize, patBubbleHandler, maskBubbleHandler, sizeof(patBubbleHandler));
    uintptr_t aBubbleSet = FindUniquePattern(textStart, textSize, patBubbleSetData, maskBubbleSetData, sizeof(patBubbleSetData));
    if (aSetCoded && aBubbleH && aBubbleSet && IsExecutable(reinterpret_cast<void*>(aSetCoded))) {
        g_SetFrameCodedText = reinterpret_cast<FnSetFrameCodedText>(aSetCoded);
        std::vector<void*> grp;
        if (InstallHook(aBubbleH, reinterpret_cast<void*>(&Hook_BubbleHandler), reinterpret_cast<void**>(&g_OrigBubbleHandler))) {
            grp.push_back(reinterpret_cast<void*>(aBubbleH));
            if (InstallHook(aBubbleSet, reinterpret_cast<void*>(&Hook_BubbleSetData), reinterpret_cast<void**>(&g_OrigBubbleSetData))) {
                bubbleOk = true;
            } else {
                RollbackHooks(grp);
                g_OrigBubbleHandler = nullptr;
                g_HookedTargets.pop_back();
            }
        }
    }
    if (!bubbleOk) {
        g_SetFrameCodedText = nullptr;
        logMsg(LOGL_WARNING, "Speech bubble group disabled (signature mismatch or hook error).");
    }

    bool chatOk = false;
    uintptr_t aChatH = FindUniquePattern(textStart, textSize, patChatEntryHandlerIn, maskChatEntryHandlerIn, sizeof(patChatEntryHandlerIn));
    uintptr_t aChatSet = FindUniquePattern(textStart, textSize, patChatEntrySetMsg, maskChatEntrySetMsg, sizeof(patChatEntrySetMsg));
    if (aChatH && aChatSet) {
        std::vector<void*> grp;
        if (InstallHook(aChatH, reinterpret_cast<void*>(&Hook_ChatEntryHandler), reinterpret_cast<void**>(&g_OrigChatEntryHandler))) {
            grp.push_back(reinterpret_cast<void*>(aChatH));
            if (InstallHook(aChatSet, reinterpret_cast<void*>(&Hook_ChatEntrySetMsg), reinterpret_cast<void**>(&g_OrigChatEntrySetMsg))) {
                chatOk = true;
            } else {
                RollbackHooks(grp);
                g_OrigChatEntryHandler = nullptr;
                g_HookedTargets.pop_back();
            }
        }
    }
    if (!chatOk) {
        logMsg(LOGL_WARNING, "ChatLog group disabled (signature mismatch or hook error).");
    }

    if (bubbleOk || chatOk) {
        logMsg(LOGL_INFO, "Active (owner-scoped speech bubble + chatbox NPC refresh).");
    }
}

static void AddonUnload() {
    g_Unloading.store(true, std::memory_order_release);
    for (void* t : g_HookedTargets) {
        if (g_Api && g_Api->MinHook_Disable) g_Api->MinHook_Disable(t);
    }
    for (int i = 0; i < 2000 && g_ActiveCallbacks.load(std::memory_order_acquire) > 0; ++i) {
        Sleep(1);
    }
    bool drained = (g_ActiveCallbacks.load(std::memory_order_acquire) == 0);
    if (drained) {
        for (void* t : g_HookedTargets) {
            if (g_Api && g_Api->MinHook_Remove) g_Api->MinHook_Remove(t);
        }
        g_HookedTargets.clear();
        g_OrigBubbleHandler = nullptr;
        g_OrigBubbleSetData = nullptr;
        g_OrigChatEntrySetMsg = nullptr;
        g_OrigChatEntryHandler = nullptr;
        std::lock_guard<std::mutex> lk(g_PendingMtx);
        g_PendingBubbles.clear();
        g_PendingChats.clear();
    }
    if (g_Api && g_Api->Log) {
        g_Api->Log(LOGL_INFO, "DialogueRefresh", drained ? "Addon unloaded cleanly." : "Addon unloading with active callbacks; skipping MinHook_Remove.");
    }
}

static AddonDefinition_t AddonDef = {
    ADDON_SIGNATURE,
    NEXUS_API_VERSION,
    ADDON_NAME,
    { 1, 0, 0, 0 },
    ADDON_AUTHOR,
    ADDON_DESCRIPTION,
    AddonLoad,
    AddonUnload,
    AF_DisableHotloading,
    UP_None,
    nullptr
};

extern "C" __declspec(dllexport) AddonDefinition_t* GetAddonDef() {
    return &AddonDef;
}

BOOL APIENTRY DllMain(HMODULE hModule, DWORD ul_reason_for_call, LPVOID lpReserved) {
    if (ul_reason_for_call == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(hModule);
    }
    return TRUE;
}
