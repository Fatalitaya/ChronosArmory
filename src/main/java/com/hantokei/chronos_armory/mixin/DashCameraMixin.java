package com.hantokei.chronos_armory.mixin;

import com.hantokei.chronos_armory.DashCamera;
import net.minecraft.client.Camera;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(Camera.class)
public abstract class DashCameraMixin {
    @Shadow public abstract Vec3 getPosition();
    @Shadow protected abstract void setPosition(Vec3 position);

    @Inject(method="setup",at=@At(value="INVOKE",target="Lnet/minecraft/client/Camera;setPosition(DDD)V",shift=At.Shift.AFTER))
    private void chronosArmory$smoothDash(BlockGetter level,Entity entity,boolean detached,
                                          boolean reverse,float partialTick,CallbackInfo ci) {
        Vec3 offset=DashCamera.offset(entity);
        if(offset==Vec3.ZERO)return;
        Vec3 eye=getPosition();
        var hit=level.clip(new ClipContext(eye,eye.add(offset),ClipContext.Block.VISUAL,ClipContext.Fluid.NONE,entity));
        setPosition(hit.getLocation());
    }
}
