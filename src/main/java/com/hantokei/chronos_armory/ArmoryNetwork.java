package com.hantokei.chronos_armory;

import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.*;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;

public final class ArmoryNetwork {
    static final String NULL_ULTIMATE_PERCENT = "chronos_armory_null_ultimate_percent";

    public record NullUltimateCharge(int percent) implements CustomPacketPayload {
        public static final Type<NullUltimateCharge> TYPE = new Type<>(
                ResourceLocation.fromNamespaceAndPath(ChronosArmory.MODID, "null_ultimate_charge"));
        public static final StreamCodec<RegistryFriendlyByteBuf, NullUltimateCharge> CODEC =
                ByteBufCodecs.VAR_INT.map(NullUltimateCharge::new, NullUltimateCharge::percent).cast();

        @Override
        public Type<NullUltimateCharge> type() { return TYPE; }
    }

    public record DashTravel(net.minecraft.world.phys.Vec3 travel) implements CustomPacketPayload {
        public static final Type<DashTravel> TYPE=new Type<>(ResourceLocation.fromNamespaceAndPath(ChronosArmory.MODID,"dash_travel"));
        public static final StreamCodec<RegistryFriendlyByteBuf,DashTravel> CODEC=StreamCodec.of(
                (buf,packet)->buf.writeVec3(packet.travel()),buf->new DashTravel(buf.readVec3()));
        public Type<DashTravel> type(){return TYPE;}
    }

    public record Input(int action) implements CustomPacketPayload {
        public static final Type<Input> TYPE=new Type<>(ResourceLocation.fromNamespaceAndPath(ChronosArmory.MODID,"skill_input"));
        public static final StreamCodec<RegistryFriendlyByteBuf,Input> CODEC=ByteBufCodecs.VAR_INT.map(Input::new,Input::action).cast();
        public Type<? extends CustomPacketPayload> type(){return TYPE;}
    }
    public record Hidden(java.util.UUID player,boolean hidden) implements CustomPacketPayload {
        public static final Type<Hidden> TYPE=new Type<>(ResourceLocation.fromNamespaceAndPath(ChronosArmory.MODID,"hidden"));
        public static final StreamCodec<RegistryFriendlyByteBuf,Hidden> CODEC=StreamCodec.composite(net.minecraft.core.UUIDUtil.STREAM_CODEC,Hidden::player,ByteBufCodecs.BOOL,Hidden::hidden,Hidden::new);
        public Type<? extends CustomPacketPayload> type(){return TYPE;}
    }
    public static final java.util.Set<java.util.UUID> HIDDEN=new java.util.HashSet<>();
    public static void register(RegisterPayloadHandlersEvent event){
        event.registrar("1").playToClient(DashTravel.TYPE,DashTravel.CODEC,
                (packet,context)->context.enqueueWork(()->DashCamera.start(packet.travel())));
        event.registrar("1").playToClient(NullUltimateCharge.TYPE, NullUltimateCharge.CODEC,
                (packet, context) -> context.enqueueWork(() -> context.player().getPersistentData()
                        .putInt(NULL_ULTIMATE_PERCENT, packet.percent())));
        event.registrar("1").playToClient(Hidden.TYPE,Hidden.CODEC,(packet,context)->context.enqueueWork(()->{if(packet.hidden)HIDDEN.add(packet.player);else HIDDEN.remove(packet.player);}));event.registrar("1").playToServer(Input.TYPE,Input.CODEC,(packet,context)->context.enqueueWork(()->{if(context.player() instanceof ServerPlayer p&&packet.action>=0&&packet.action<=2)ArmoryAbilities.input(p,packet.action);}));}
}
