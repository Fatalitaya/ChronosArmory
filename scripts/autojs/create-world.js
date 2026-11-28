/* Run on the client, once per fresh validation directory. */
function cls(name) { return Java.loadClass(name); }
var mc = cls("net.minecraft.client.Minecraft").getInstance();
var worldName = "ChronosValidation";
var saves = mc.gameDirectory.toPath().resolve("saves").resolve(worldName);
if (mc.level !== null || cls("java.nio.file.Files").exists(saves)) {
    throw new Error("A fresh validation directory is required");
}
mc.options.pauseOnLostFocus = false;
mc.options.renderDistance().set(3);
mc.options.simulationDistance().set(5);
var Settings = cls("net.minecraft.world.level.LevelSettings");
var rules = new (cls("net.minecraft.world.level.GameRules"))();
var settings = new Settings(worldName, cls("net.minecraft.world.level.GameType").CREATIVE,
    false, cls("net.minecraft.world.Difficulty").NORMAL, true, rules,
    cls("net.minecraft.world.level.WorldDataConfiguration").DEFAULT);
var options = new (cls("net.minecraft.world.level.levelgen.WorldOptions"))(42, false, false);
mc.createWorldOpenFlows().createFreshLevel(worldName, settings, options, function (access) {
    var presets = access.registryOrThrow(cls("net.minecraft.core.registries.Registries").WORLD_PRESET);
    return presets.getOrThrow(cls("net.minecraft.world.level.levelgen.presets.WorldPresets").FLAT).createWorldDimensions();
}, mc.screen);
JSON.stringify(true);
