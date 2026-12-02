#include "Nexus.h"
#include <windows.h>
#include <psapi.h>
#include <atomic>
#include <unordered_map>
#include <vector>
#include <string>
#include <fstream>
#include <sstream>

// Addon metadata
#define ADDON_NAME        "GW2 Turkish Font Injector"
#define ADDON_AUTHOR      "Euphrates6"
#define ADDON_DESCRIPTION "Authentic Turkish Font & Glyph Injector (ı, İ, ş, Ş, ğ, Ğ) for Guild Wars 2"
#define ADDON_SIGNATURE   0x5455524B // 'TURK' (1414877771)

HMODULE g_hModule = NULL;
AddonAPI_t* APIDefs = nullptr;

struct AtlasEntry {
    const uint8_t* data;
    uint32_t size;
};

static std::unordered_map<uint32_t, std::vector<AtlasEntry>> g_atlases;
static std::vector<uint8_t> g_diskAtlasBlob;
static const uint8_t* g_activeBlobPtr = nullptr;
static size_t g_activeBlobSize = 0;
static SRWLOCK g_atlasLock = SRWLOCK_INIT;
static std::atomic<bool> g_unloading{false};
static std::atomic<int32_t> g_activeCalls{0};

struct CallGuard {
    bool active;
    CallGuard() : active(false) {
        if (!g_unloading.load(std::memory_order_acquire)) {
            g_activeCalls.fetch_add(1, std::memory_order_acq_rel);
            if (!g_unloading.load(std::memory_order_acquire)) active = true;
        }
    }
    ~CallGuard() {
        g_activeCalls.fetch_sub(1, std::memory_order_acq_rel);
    }
};

// Function pointer typedef for FileHandle::GetFileData (0xDC1140)
typedef void* (*FnGetFileData)(void* pHandle, uint32_t* pOutLen);
static std::atomic<FnGetFileData> s_orig_GetFileData{nullptr};
static void* s_target_GetFileData = nullptr;

// Preserve native Gw2.dat atlases that already contain full Turkish glyphs (439870, 439878, 439886)
// or are shared with Latin-1 (439957).
static bool ShouldPreserveNativeAtlas(uint32_t fileId)
{
    return fileId == 439870 || fileId == 439878 || fileId == 439886 || fileId == 439957;
}

// Helper to check if a file exists
static bool FileExistsA(const char* path)
{
    if (!path) return false;
    DWORD attr = GetFileAttributesA(path);
    return (attr != INVALID_FILE_ATTRIBUTES && !(attr & FILE_ATTRIBUTE_DIRECTORY));
}

// Check if Font Injector was disabled via Hub toggle
static bool IsFontInjectorDisabled()
{
    if (FileExistsA("addons\\turkish_font.disabled") || FileExistsA("turkish_font.disabled")) {
        return true;
    }
    if (APIDefs && APIDefs->Paths_GetAddonDirectory) {
        const char* p = APIDefs->Paths_GetAddonDirectory("turkish_font.disabled");
        if (p && FileExistsA(p)) return true;
    }
    return false;
}

// Check if early-boot version.dll proxy already installed the font hook
typedef int (__stdcall *FnIsTurkishFontHookActive)();
static bool IsEarlyBootHookActive()
{
    HMODULE hVer = GetModuleHandleA("version.dll");
    if (!hVer) return false;
    FnIsTurkishFontHookActive fn = (FnIsTurkishFontHookActive)GetProcAddress(hVer, "IsTurkishFontHookActive");
    if (fn && fn() == 1) {
        return true;
    }
    return false;
}

// Detour implementation for FileHandle::GetFileData
void* Detour_GetFileData(void* pHandle, uint32_t* pOutLen)
{
    CallGuard cg;
    FnGetFileData origFn = s_orig_GetFileData.load(std::memory_order_acquire);
    void* origRet = origFn ? origFn(pHandle, pOutLen) : nullptr;

    if (!cg.active || g_unloading.load(std::memory_order_acquire) || !pHandle || !origRet || !pOutLen || *pOutLen == 0) {
        return origRet;
    }

    uintptr_t pBuf = *(const uintptr_t*)((const char*)pHandle + 0x10);
    if (pBuf <= 0x10000) {
        return origRet;
    }

    uint32_t fileId = *(const uint32_t*)((const char*)pBuf + 0x14);
    if (ShouldPreserveNativeAtlas(fileId)) {
        return origRet;
    }

    AtlasEntry chosen = { nullptr, 0 };
    uint32_t origLen = *pOutLen;

    AcquireSRWLockShared(&g_atlasLock);
    auto it = g_atlases.find(fileId);
    if (it != g_atlases.end() && !it->second.empty()) {
        const auto& variants = it->second;
        chosen = variants.back();
        if (variants.size() > 1 && origLen >= 4) {
            const uint8_t* origBytes = (const uint8_t*)origRet;
            bool exact = false;
            for (const auto& v : variants) {
                if (v.size >= 4 && memcmp(v.data, origBytes, 4) == 0) {
                    chosen = v;
                    exact = true;
                    break;
                }
            }
            if (!exact) {
                int64_t bestDiff = INT64_MAX;
                for (const auto& v : variants) {
                    int64_t diff = (int64_t)v.size - (int64_t)origLen;
                    if (diff < 0) diff = -diff;
                    if (diff < bestDiff) {
                        bestDiff = diff;
                        chosen = v;
                    }
                }
            }
        }
    }
    ReleaseSRWLockShared(&g_atlasLock);

    if (chosen.data) {
        *pOutLen = chosen.size;
        return (void*)chosen.data;
    }

    return origRet;
}

// Pattern scanner helper with authoritative mapped image bounds (K32GetModuleInformation)
static uintptr_t FindPattern(HMODULE hMod, const unsigned char* pattern, const char* mask, size_t patternLen)
{
    if (!hMod) return 0;
    uintptr_t result = 0;

    MODULEINFO modInfo = {};
    if (!K32GetModuleInformation(GetCurrentProcess(), hMod, &modInfo, sizeof(modInfo))) {
        return 0;
    }
    const size_t imgSize = (size_t)modInfo.SizeOfImage;
    const unsigned char* modBase = (const unsigned char*)modInfo.lpBaseOfDll;
    if (!modBase || imgSize < sizeof(IMAGE_DOS_HEADER)) return 0;

    IMAGE_DOS_HEADER* dos = (IMAGE_DOS_HEADER*)modBase;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return 0;
    if (dos->e_lfanew <= 0 || (size_t)dos->e_lfanew + sizeof(IMAGE_NT_HEADERS) > imgSize) return 0;

    IMAGE_NT_HEADERS* nt = (IMAGE_NT_HEADERS*)(modBase + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE) return 0;

    size_t secTableOffset = (size_t)dos->e_lfanew + offsetof(IMAGE_NT_HEADERS, OptionalHeader) + nt->FileHeader.SizeOfOptionalHeader;
    size_t secTableSize = (size_t)nt->FileHeader.NumberOfSections * sizeof(IMAGE_SECTION_HEADER);
    if (secTableOffset > imgSize || secTableSize > imgSize - secTableOffset) return 0;

    IMAGE_SECTION_HEADER* sec = (IMAGE_SECTION_HEADER*)(modBase + secTableOffset);
    for (WORD i = 0; i < nt->FileHeader.NumberOfSections; ++i, ++sec)
    {
        if (memcmp(sec->Name, ".text", 5) == 0)
        {
            if (sec->VirtualAddress >= imgSize) continue;
            const unsigned char* base = modBase + sec->VirtualAddress;
            size_t maxAvail = imgSize - sec->VirtualAddress;
            size_t size = sec->Misc.VirtualSize < maxAvail ? (size_t)sec->Misc.VirtualSize : maxAvail;

            if (size < patternLen) continue;

            for (size_t j = 0; j <= size - patternLen; ++j)
            {
                bool found = true;
                for (size_t k = 0; k < patternLen; ++k)
                {
                    if (mask[k] == 'x' && base[j + k] != pattern[k]) {
                        found = false;
                        break;
                    }
                }
                if (found) {
                    if (result != 0) {
                        return 0; // Fail-closed on ambiguous multiple matches
                    }
                    result = (uintptr_t)(base + j);
                }
            }
        }
    }
    return result;
}

// Load atlases from memory blob
static bool ParseAtlasBlob(const uint8_t* blob, size_t blobSize)
{
    if (!blob || blobSize < 4) return false;

    uint32_t count = *(const uint32_t*)blob;
    size_t offset = 4;
    g_atlases.clear();

    for (uint32_t i = 0; i < count; ++i)
    {
        if (offset + 8 > blobSize) break;
        uint32_t fileId = *(const uint32_t*)(blob + offset);
        uint32_t length = *(const uint32_t*)(blob + offset + 4);
        offset += 8;

        if (offset + length > blobSize) break;
        g_atlases[fileId].push_back({ blob + offset, length });
        offset += length;
    }

    return !g_atlases.empty();
}

// Load atlas blob from disk or resource
static bool LoadAtlasData()
{
    if (APIDefs && APIDefs->Paths_GetAddonDirectory)
    {
        const char* path = APIDefs->Paths_GetAddonDirectory("turkish_atlases.bin");
        if (path)
        {
            std::ifstream file(path, std::ios::binary | std::ios::ate);
            if (file.is_open())
            {
                size_t size = (size_t)file.tellg();
                if (size > 4)
                {
                    g_diskAtlasBlob.resize(size);
                    file.seekg(0, std::ios::beg);
                    file.read((char*)g_diskAtlasBlob.data(), size);
                    if (ParseAtlasBlob(g_diskAtlasBlob.data(), size))
                    {
                        g_activeBlobPtr = g_diskAtlasBlob.data();
                        g_activeBlobSize = size;
                        return true;
                    }
                }
            }
        }
    }

    HRSRC hRes = FindResource(g_hModule, MAKEINTRESOURCE(1), RT_RCDATA);
    if (hRes)
    {
        HGLOBAL hMem = LoadResource(g_hModule, hRes);
        if (hMem)
        {
            const uint8_t* data = (const uint8_t*)LockResource(hMem);
            size_t size = SizeofResource(g_hModule, hRes);
            if (data && size > 4)
            {
                if (ParseAtlasBlob(data, size))
                {
                    g_activeBlobPtr = data;
                    g_activeBlobSize = size;
                    return true;
                }
            }
        }
    }

    return false;
}

// Addon lifecycle functions
void AddonLoad(AddonAPI_t* aAPI)
{
    APIDefs = aAPI;
    if (!APIDefs) return;

    if (IsFontInjectorDisabled()) {
        APIDefs->Log(LOGL_INFO, "TurkishFont", "GW2 Turkish Font Injector is disabled via user configuration (6-char ASCII fallback mode active).");
        return;
    }

    if (IsEarlyBootHookActive()) {
        APIDefs->Log(LOGL_INFO, "TurkishFont", "Early-boot Turkish font hook is already active via version.dll; skipping duplicate Nexus hook.");
        return;
    }

    g_unloading.store(false, std::memory_order_release);
    APIDefs->Log(LOGL_INFO, "TurkishFont", "Initializing GW2 Turkish Font Injector...");

    if (!LoadAtlasData()) {
        APIDefs->Log(LOGL_CRITICAL, "TurkishFont", "ERROR: Could not load turkish_atlases.bin from disk or resource!");
        return;
    }

    const unsigned char pattern[] = {
        0x48, 0x89, 0x5C, 0x24, 0x10, 0x57, 0x48, 0x83, 0xEC, 0x30,
        0x48, 0x8B, 0xFA, 0x48, 0x8B, 0xD9, 0x48, 0x85, 0xC9, 0x75, 0x00,
        0x41, 0xB8, 0x00, 0x00, 0x00, 0x00, 0x48, 0x8D, 0x15, 0x00, 0x00, 0x00, 0x00,
        0x48, 0x8D, 0x0D, 0x00, 0x00, 0x00, 0x00, 0xE8, 0x00, 0x00, 0x00, 0x00,
        0xF6, 0x43, 0x28, 0x01, 0x75, 0x00
    };
    const char mask[] = "xxxxxxxxxxxxxxxxxxxx?xx????xxx????xxx????x????xxxxx?";
    static_assert(sizeof(mask) - 1 == sizeof(pattern), "pattern/mask length mismatch");

    HMODULE hGw2 = GetModuleHandleA(NULL);
    uintptr_t targetAddr = FindPattern(hGw2, pattern, mask, sizeof(pattern));

    if (!targetAddr) {
        APIDefs->Log(LOGL_CRITICAL, "TurkishFont", "ERROR: Could not resolve unique FileHandle::GetFileData signature in Gw2-64.exe!");
        return;
    }

    s_target_GetFileData = (void*)targetAddr;

    if (APIDefs->MinHook_Create && APIDefs->MinHook_Enable)
    {
        FnGetFileData origTrampoline = nullptr;
        EMHStatus status = APIDefs->MinHook_Create(
            s_target_GetFileData,
            (LPVOID)Detour_GetFileData,
            (LPVOID*)&origTrampoline
        );

        if (status == MH_OK)
        {
            s_orig_GetFileData.store(origTrampoline, std::memory_order_release);
            status = APIDefs->MinHook_Enable(s_target_GetFileData);
            if (status == MH_OK) {
                char msg[128];
                snprintf(msg, sizeof(msg), "SUCCESS: FileHandle::GetFileData hooked at 0x%p (%zu Turkish font atlas IDs ready)", s_target_GetFileData, g_atlases.size());
                APIDefs->Log(LOGL_INFO, "TurkishFont", msg);
                return;
            }
        }

        char err[128];
        snprintf(err, sizeof(err), "ERROR: MinHook failed with status %d", (int)status);
        APIDefs->Log(LOGL_CRITICAL, "TurkishFont", err);
    }
}

void AddonUnload()
{
    g_unloading.store(true, std::memory_order_release);

    if (APIDefs && s_target_GetFileData)
    {
        if (APIDefs->MinHook_Disable) {
            APIDefs->MinHook_Disable(s_target_GetFileData);
        }
        for (int i = 0; i < 500 && g_activeCalls.load(std::memory_order_acquire) > 0; ++i) {
            Sleep(1);
        }
        bool drained = (g_activeCalls.load(std::memory_order_acquire) == 0);
        if (drained && APIDefs->MinHook_Remove) {
            APIDefs->MinHook_Remove(s_target_GetFileData);
        }
        if (APIDefs->Log) {
            APIDefs->Log(LOGL_INFO, "TurkishFont", drained ? "Addon unloaded, hook removed." : "Addon unloading with active detour calls; retaining buffer.");
        }
        if (!drained) {
            s_target_GetFileData = nullptr;
            return;
        }
    }

    AcquireSRWLockExclusive(&g_atlasLock);
    s_target_GetFileData = nullptr;
    s_orig_GetFileData.store(nullptr, std::memory_order_release);
    g_atlases.clear();
    g_diskAtlasBlob.clear();
    g_activeBlobPtr = nullptr;
    g_activeBlobSize = 0;
    ReleaseSRWLockExclusive(&g_atlasLock);
}

static AddonDefinition_t AddonDef = {
    ADDON_SIGNATURE,
    NEXUS_API_VERSION,
    ADDON_NAME,
    { 1, 3, 0, 0 },
    ADDON_AUTHOR,
    ADDON_DESCRIPTION,
    AddonLoad,
    AddonUnload,
    AF_DisableHotloading,
    UP_None,
    nullptr
};

extern "C" __declspec(dllexport) AddonDefinition_t* GetAddonDef()
{
    return &AddonDef;
}

BOOL APIENTRY DllMain(HMODULE hModule, DWORD ul_reason_for_call, LPVOID lpReserved)
{
    if (ul_reason_for_call == DLL_PROCESS_ATTACH)
    {
        g_hModule = hModule;
        DisableThreadLibraryCalls(hModule);
    }
    return TRUE;
}

