// Reviewed client-only bridge for the four STATIC armor sets in this pack.
// Only the tagged carrier textures activate it. Untagged entity/armor textures
// and every non-armor feature combination retain the target vanilla path.
// Existing PNGs are not edited; see profiles/client-armor-repair/README.md.
#ifndef IA_REVIEWED_ARMOR_BRIDGE_GLSL
#define IA_REVIEWED_ARMOR_BRIDGE_GLSL

#if defined(PER_FACE_LIGHTING) && defined(NO_OVERLAY) && defined(ALPHA_CUTOUT) && !defined(EMISSIVE) && !defined(OIT) && !defined(APPLY_TEXTURE_MATRIX) && !defined(DISSOLVE) && !defined(NO_CARDINAL_LIGHTING)
#define IA_ARMOR_BRIDGE

#ifdef IA_ARMOR_VERTEX
#ifdef IA_ARMOR_EXPLICIT_LOCATIONS
layout(location = 8) flat out ivec3 iaArmorDye;
layout(location = 9) out vec2 iaArmorLight;
#else
flat out ivec3 iaArmorDye;
out vec2 iaArmorLight;
#endif

void iaArmorVertex(vec4 rawColor, vec2 directionalLight) {
    iaArmorDye = ivec3(floor(rawColor.rgb * 255.0 + 0.5));
    // Compute undyed lighting, rather than divide by dye channels (which can
    // be zero). Preserve the target renderer's front/back lighting convention.
    iaArmorLight = vec2(
        minecraft_mix_light_separate(-directionalLight, vec4(1.0)).r,
        minecraft_mix_light_separate(directionalLight, vec4(1.0)).r
    );
}
#endif

#ifdef IA_ARMOR_FRAGMENT
#ifdef IA_ARMOR_EXPLICIT_LOCATIONS
layout(location = 8) flat in ivec3 iaArmorDye;
layout(location = 9) in vec2 iaArmorLight;
#else
flat in ivec3 iaArmorDye;
in vec2 iaArmorLight;
#endif

int iaArmorTile(ivec3 dye) {
    if (all(equal(dye, ivec3(8, 8, 12)))) return 2;    // Darkness
    if (all(equal(dye, ivec3(83, 36, 36)))) return 3;  // Starlight
    if (all(equal(dye, ivec3(78, 25, 70)))) return 4;  // Dracula
    if (all(equal(dye, ivec3(148, 0, 123)))) return 5; // Null
    return 0; // Includes default brown: normal leather, not a custom set.
}

bool iaArmorTag(ivec2 where, ivec4 expected) {
    return all(equal(ivec4(floor(texelFetch(Sampler0, where, 0) * 255.0 + 0.5)), expected));
}

vec2 iaArmorUV(vec2 uv, vec2 size, vec2 offset, vec2 carrierSize) {
    // Clamp to the original logical image's edge texels, never a neighboring
    // tile or the control padding. No geometry, art pixels or numeric model
    // UVs are altered; only the carrier's sampling coordinates are translated.
    return (offset + clamp(uv * size, vec2(0.5), size - vec2(0.5))) / carrierSize;
}

vec4 iaArmorSample(vec2 uv, out bool undyed) {
    undyed = false;
    ivec2 size = textureSize(Sampler0, 0);
    if (all(equal(size, ivec2(832, 64)))) {
        if (iaArmorTag(ivec2(768, 32), ivec4(73, 65, 67, 255)) &&
            iaArmorTag(ivec2(769, 32), ivec4(1, 1, 0, 255)) &&
            iaArmorTag(ivec2(0, 1), ivec4(255))) {
            int tile = iaArmorTile(iaArmorDye);
            if (tile != 0) {
                undyed = true;
                return texture(Sampler0, iaArmorUV(uv, vec2(128.0, 64.0), vec2(128.0 * float(tile), 0.0), vec2(size)));
            }
            // Exact target vanilla leather pixels, copied without resampling.
            return texture(Sampler0, iaArmorUV(uv, vec2(64.0, 32.0), vec2(768.0, 0.0), vec2(size)));
        }
    } else if (all(equal(size, ivec2(65, 32)))) {
        if (iaArmorTag(ivec2(64, 0), ivec4(73, 65, 67, 255)) &&
            iaArmorTag(ivec2(64, 1), ivec4(1, 2, 0, 255))) {
            // Original use_color:false custom sets have no vanilla leather
            // overlay. Ordinary leather still has its separate, undyed pass.
            if (iaArmorTile(iaArmorDye) != 0) discard;
            undyed = true;
            return texture(Sampler0, iaArmorUV(uv, vec2(64.0, 32.0), vec2(0.0), vec2(size)));
        }
    }
    return texture(Sampler0, uv);
}

vec4 iaArmorVertexColor(vec4 vanillaColor, bool undyed) {
    if (!undyed) return vanillaColor;
    float light = gl_FrontFacing ? iaArmorLight.y : iaArmorLight.x;
    return vec4(vec3(light), vanillaColor.a);
}
#endif
#endif

#ifdef IA_ARMOR_OUTLINE
// The outline pass does not reliably carry the item's dye selector (1.21.11
// replaces vertex color with the team/glow color). Keep the baseline VANILLA
// leather alpha masks there; never sample the full carrier as one skin. This
// does not claim a set-specific custom cutout silhouette for the glow effect.
bool iaOutlineTag(ivec2 where, ivec4 expected) {
    return all(equal(ivec4(floor(texelFetch(Sampler0, where, 0) * 255.0 + 0.5)), expected));
}

vec4 iaArmorOutlineSample(vec2 uv) {
    ivec2 size = textureSize(Sampler0, 0);
    vec2 pixel = clamp(uv * vec2(64.0, 32.0), vec2(0.5), vec2(63.5, 31.5));
    if (all(equal(size, ivec2(832, 64)))) {
        if (iaOutlineTag(ivec2(768, 32), ivec4(73, 65, 67, 255)) &&
            iaOutlineTag(ivec2(769, 32), ivec4(1, 1, 0, 255)) &&
            iaOutlineTag(ivec2(0, 1), ivec4(255))) {
            return texture(Sampler0, (pixel + vec2(768.0, 0.0)) / vec2(size));
        }
    } else if (all(equal(size, ivec2(65, 32)))) {
        if (iaOutlineTag(ivec2(64, 0), ivec4(73, 65, 67, 255)) &&
            iaOutlineTag(ivec2(64, 1), ivec4(1, 2, 0, 255))) {
            return texture(Sampler0, pixel / vec2(size));
        }
    }
    return texture(Sampler0, uv);
}
#endif
#endif
