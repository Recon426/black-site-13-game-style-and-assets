shader_type canvas_item;
// Double, slightly blurred sight with dark edges, for the moment after a shot indoors.
uniform sampler2D screen : hint_screen_texture, repeat_disable, filter_linear_mipmap;
uniform float amount : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	vec2 apart = vec2(0.008, 0.003) * amount;
	float blur = 1.1 * amount;
	vec3 left = textureLod(screen, SCREEN_UV - apart, blur).rgb;
	vec3 right = textureLod(screen, SCREEN_UV + apart, blur).rgb;
	vec3 seen = mix(textureLod(screen, SCREEN_UV, blur * 0.5).rgb, 0.5 * (left + right), 0.8 * amount);
	float edge = smoothstep(0.25, 0.85, distance(UV, vec2(0.5)));
	COLOR = vec4(seen * (1.0 - 0.6 * amount * edge), 1.0);
}
