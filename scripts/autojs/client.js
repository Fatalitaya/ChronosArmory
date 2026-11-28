function cls(name) { return Java.loadClass(name); }
var mc = cls("net.minecraft.client.Minecraft").getInstance();
function key(action, pressed) {
    if (mc.screen !== null) throw new Error("Unexpected screen: " + mc.screen);
    for (var mapping of mc.options.keyMappings) {
        if (String(mapping.getName()) === "key.chronos_armory." + action) {
            if (action === "ultimate") cls("net.minecraft.client.KeyMapping").click(mapping.getKey());
            else mapping.setDown(pressed);
            return true;
        }
    }
    throw new Error("Missing mapping: " + action);
}
function connect(port) {
    var address = "127.0.0.1:" + port;
    var Data = cls("net.minecraft.client.multiplayer.ServerData");
    cls("net.minecraft.client.gui.screens.ConnectScreen").startConnecting(
        new (cls("net.minecraft.client.gui.screens.TitleScreen"))(), mc,
        cls("net.minecraft.client.multiplayer.resolver.ServerAddress").parseString(address),
        new Data("ChronosValidation", address, Data.Type.OTHER), false, null);
    return true;
}
function inspectWeapon(name) {
    var item = mc.player.getMainHandItem();
    var base = String(item.getItem().assetName());
    var resources = ["geo/" + base + ".geo.json", "textures/item/" + base + ".png",
        "animations/" + base + ".animation.json"];
    for (var path of resources) {
        var id = cls("net.minecraft.resources.ResourceLocation").parse("chronos_armory:" + path);
        if (mc.getResourceManager().getResource(id).isEmpty()) throw new Error("Missing " + id);
    }
    var key = "item.chronos_armory." + name.toLowerCase();
    var translations = cls("net.minecraft.client.resources.language.I18n");
    for (var i = 0; i < 4; ++i) {
        if (!translations.exists(key + ".tooltip.skill" + i)) throw new Error("Missing skill text " + key);
    }
    var ctx = cls("net.minecraft.world.item.Item$TooltipContext").of(mc.level);
    var lines = item.getTooltipLines(ctx, mc.player, cls("net.minecraft.world.item.TooltipFlag").NORMAL);
    var hint = String(translations.get("tooltip.chronos_armory.details"));
    for (var line of lines) if (String(line.getString()) === hint) return true;
    throw new Error("Missing tooltip hint on " + key);
}
