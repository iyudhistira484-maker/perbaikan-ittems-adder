#version 330

#moj_import <minecraft:dynamictransforms.glsl>

uniform sampler2D Sampler0;

in vec4 vertexColor;
in vec2 texCoord0;

out vec4 fragColor;

#define IA_ARMOR_OUTLINE
#moj_import <ia_armor_repair:armor_bridge.glsl>

void main() {
    vec4 color = iaArmorOutlineSample(texCoord0);
    if (color.a == 0.0) {
        discard;
    }
    fragColor = vec4(ColorModulator.rgb * vertexColor.rgb, ColorModulator.a);
}
