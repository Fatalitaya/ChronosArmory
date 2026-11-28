package com.hantokei.chronos_armory;

import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.vertex.VertexConsumer;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import org.joml.Matrix4f;

final class NullUltimateHud {
    static final ResourceLocation ID = ResourceLocation.fromNamespaceAndPath(ChronosArmory.MODID, "null_ultimate");
    private static final ResourceLocation ICON = ID.withPrefix("hud/");
    private static final int GOLD = 0xffffbb48;
    private static final int CYAN = 0xff86f6ff;

    static void render(GuiGraphics gui, DeltaTracker time) {
        var mc = Minecraft.getInstance();
        var player = mc.player;
        if (mc.options.hideGui || player == null || !player.isAlive() || player.isSpectator()
                || !player.getMainHandItem().is(ArmoryItems.NULL.get())
                || !player.getPersistentData().contains(ArmoryNetwork.NULL_ULTIMATE_PERCENT)) return;

        int percent = player.getPersistentData().getInt(ArmoryNetwork.NULL_ULTIMATE_PERCENT);
        boolean ready = percent == 100;
        Component label = ready ? ArmoryClient.ULTIMATE.getTranslatedKeyMessage() : Component.literal(percent + "%");
        int halfLabel = Math.max(8, (mc.font.width(label) + 1) / 2 + 3);
        int x = Math.min(gui.guiWidth() / 2 + 141, gui.guiWidth() - Math.max(24, halfLabel) - 4);
        int y = gui.guiHeight() - 34;
        int accent = ready ? CYAN : GOLD;

        arc(gui, x, y, 0, 21, 0, 1, 0xdf101822);
        arc(gui, x, y, 16, 19, 0, 1, 0xff47505b);
        arc(gui, x, y, 16, 19, 0, percent / 100f, accent);
        for (int quarter = 0; quarter < 4; quarter++) {
            float start = quarter / 4f + 0.015f;
            arc(gui, x, y, 20, 21, start, start + 0.22f, ready ? CYAN : 0xffaab2b9);
        }
        if (ready) {
            float ticks = player.tickCount + time.getGameTimeDeltaPartialTick(false);
            int alpha = (int) (65 + 35 * Mth.sin(ticks * 0.15f));
            arc(gui, x, y, 21, 23, 0, 1, (alpha << 24) | 0x40dfff);
        }
        gui.flush();
        RenderSystem.enableBlend();
        gui.blitSprite(ICON, x - 12, y - 12, 24, 24);
        RenderSystem.disableBlend();

        int labelY = y + 17;
        gui.fill(x - halfLabel, labelY - 1, x + halfLabel, labelY + 10, ready ? CYAN : 0xff232c35);
        gui.drawCenteredString(mc.font, label, x, labelY + 1, ready ? 0xff14252b : 0xffffffff);
    }

    // Fractions of a clockwise turn, starting at twelve o'clock.
    private static void arc(GuiGraphics gui, int x, int y, int inner, int outer, float start, float end, int color) {
        int steps = Mth.ceil((end - start) * 80);
        VertexConsumer out = gui.bufferSource().getBuffer(RenderType.gui());
        Matrix4f pose = gui.pose().last().pose();
        float dx = Mth.sin(start * Mth.TWO_PI);
        float dy = -Mth.cos(start * Mth.TWO_PI);
        for (int i = 1; i <= steps; i++) {
            float angle = (start + (end - start) * i / steps) * Mth.TWO_PI;
            float nextX = Mth.sin(angle);
            float nextY = -Mth.cos(angle);
            out.addVertex(pose, x + dx * outer, y + dy * outer, 0).setColor(color);
            out.addVertex(pose, x + dx * inner, y + dy * inner, 0).setColor(color);
            out.addVertex(pose, x + nextX * inner, y + nextY * inner, 0).setColor(color);
            out.addVertex(pose, x + nextX * outer, y + nextY * outer, 0).setColor(color);
            dx = nextX;
            dy = nextY;
        }
    }
}
