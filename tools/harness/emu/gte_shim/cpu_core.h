/* the few names gte.cpp takes from the rest of the emulator */
#pragma once
#include "gte_types.h"
#include <cstdint>
enum class DisplayAspectRatio { Auto, PAR1_1, MatchWindow, Custom, R4_3, R16_9, R19_9, R20_9 };
namespace CPU { struct State { GTE::Regs gte_regs; }; extern State g_state; inline void AddGTETicks(int) {} }
struct Settings { bool gpu_widescreen_hack, gpu_pgxp_enable, gpu_pgxp_culling, gpu_pgxp_preserve_proj_fp; DisplayAspectRatio display_aspect_ratio; uint32_t display_aspect_ratio_custom_numerator, display_aspect_ratio_custom_denominator; };
extern Settings g_settings;
struct HostDisplay { int GetWindowWidth() const { return 4; } int GetWindowHeight() const { return 3; } };
struct HostInterface { HostDisplay* GetDisplay() { return nullptr; } }; extern HostInterface* g_host_interface;
namespace PGXP { inline void GTE_PushSXYZ2f(float, float, float, uint32_t) {} inline bool GTE_NCLIP_valid(uint32_t, uint32_t, uint32_t) { return false; } inline float GTE_NCLIP() { return 0; } }
