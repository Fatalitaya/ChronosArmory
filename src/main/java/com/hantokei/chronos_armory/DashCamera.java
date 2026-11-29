package com.hantokei.chronos_armory;

import net.minecraft.Util;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.Vec3;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.client.event.ClientPlayerNetworkEvent;
import net.neoforged.neoforge.client.event.ViewportEvent;

@EventBusSubscriber(modid=ChronosArmory.MODID,value=Dist.CLIENT)
public final class DashCamera {
    private static LocalPlayer player;
    private static Vec3 initialOffset=Vec3.ZERO;
    private static long started;
    private static double durationMillis;
    private static double strength;

    static void start(Vec3 travel) {
        var current=Minecraft.getInstance().player;
        if(current==null)return;
        long now=Util.getMillis();
        initialOffset=offset(current,now).subtract(travel);
        player=current;
        started=now;
        double distance=travel.length();
        durationMillis=Math.clamp(75+distance*8,80,240);
        strength=Math.min(1,distance/6);
    }

    private static double progress(Entity entity,long now) {
        if(player==null || entity!=player || !player.isAlive())return 1;
        return Math.clamp((now-started)/durationMillis,0,1);
    }

    private static Vec3 offset(Entity entity,long now) {
        double t=progress(entity,now);
        if(t>=1)return Vec3.ZERO;
        // Smoothstep starts and ends with zero camera velocity.
        return initialOffset.scale(1-t*t*(3-2*t));
    }

    public static Vec3 offset(Entity entity) {
        return offset(entity,Util.getMillis());
    }

    @SubscribeEvent
    public static void fov(ViewportEvent.ComputeFov event) {
        if(!event.usedConfiguredFov())return;
        double t=progress(event.getCamera().getEntity(),Util.getMillis());
        if(t>=1)return;
        double pulse=6.75*t*(1-t)*(1-t);
        double scale=Minecraft.getInstance().options.fovEffectScale().get();
        event.setFOV(event.getFOV()+7*strength*pulse*scale);
    }

    @SubscribeEvent
    public static void logout(ClientPlayerNetworkEvent.LoggingOut event) {
        player=null;
        initialOffset=Vec3.ZERO;
    }
}
