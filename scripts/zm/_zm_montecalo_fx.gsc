#using scripts\codescripts\struct;
#using scripts\shared\clientfield_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\system_shared;
#using scripts\shared\util_shared;

#insert scripts\shared\shared.gsh;
#insert scripts\shared\version.gsh;

#precache( "fx", "smoke/fx_smk_line_25_black" );
#precache( "fx", "fire/fx_fire_barrel_30x30" );
#precache( "fx", "fire/fx_fire_barrel_embers_30x30" );
#precache( "fx", "fog/fx_fog_ground_flat_rolling_slow_sm" );
#precache( "fx", "fog/fx_fog_ground_light_wind_150x150" );
#precache( "fx", "dlc0/factory/fx_fog_ground_light_md_factory" );
#precache( "fx", "dlc0/factory/fx_dust_motes_150x150_factory" );
#precache( "fx", "animals/fx_moth_light_source_white" );
#precache( "fx", "fire/fx_fire_embers_rubble_10x10" );
#precache( "fx", "fire/fx_fire_ground_rubble_50x50" );
#precache( "fx", "water/fx_water_drip_point_1x1_physics" );
#precache( "fx", "water/fx_water_drip_point_slow" );
#precache( "fx", "dlc0/factory/fx_dust_motes_tinhat_factory" );
#precache( "fx", "dlc0/factory/fx_dust_fall_sm_factory" );
#precache( "fx", "electric/fx_elec_sparks_sm_int_factory_zmb" );
#precache( "fx", "electric/fx_elec_sparks_burst_sm_physx_wind" );
#precache( "fx", "light/fx_light_barrel_fire_factory_zmb" );
#precache( "fx", "fire/fx_embers_ground_blowing_sm" );
#precache( "fx", "debris/fx_debris_ash_float_lg" );
#precache( "fx", "dlc0/factory/fx_smk_ground_rubble_50x50_factory" );

#namespace zm_montecalo_fx;

//*****************************************************************************
// FX (lado servidor) - Registro de clientfields y puente hacia _zm_montecalo_fx.csc
//
// IMPORTANTE: el orden y los bits de los clientfields de este archivo deben
// coincidir EXACTAMENTE con los de _zm_montecalo_fx.csc.
//
//   world  montecalo_blood_moon   1 bit  -> 1 durante la Luna de Sangre
//   world  montecalo_crystal_hit  6 bits -> id del cristal roto (1..63)
//   world  montecalo_trap_active  1 bit  -> 1 mientras la trampa esta activa
//   world  montecalo_exfil_state  2 bits -> 0 reposo, 1 aguante, 2 exito, 3 helicoptero posado
//*****************************************************************************

function autoexec __init__sytem__()
{
	system::register( "zm_montecalo_fx", &__init__, &__main__, undefined );
}

function __init__()
{
	clientfield::register( "world", "montecalo_blood_moon",  VERSION_SHIP, 1, "int" );
	clientfield::register( "world", "montecalo_crystal_hit", VERSION_SHIP, 6, "int" );
	clientfield::register( "world", "montecalo_trap_active", VERSION_SHIP, 1, "int" );
	clientfield::register( "world", "montecalo_exfil_state", VERSION_SHIP, 2, "int" );

	level._effect[ "kart_engine_smoke" ]  = "smoke/fx_smk_line_25_black";
	level._effect[ "kart_engine_fire" ]   = "fire/fx_fire_barrel_30x30";
	level._effect[ "kart_engine_embers" ] = "fire/fx_fire_barrel_embers_30x30";

	level._effect[ "ground_fog_slow" ]    = "fog/fx_fog_ground_flat_rolling_slow_sm";
	level._effect[ "ground_fog_wind" ]    = "fog/fx_fog_ground_light_wind_150x150";
	level._effect[ "ground_fog_factory" ] = "dlc0/factory/fx_fog_ground_light_md_factory";
	level._effect[ "light_motes" ]        = "dlc0/factory/fx_dust_motes_150x150_factory";
	level._effect[ "light_moths" ]        = "animals/fx_moth_light_source_white";
	level._effect[ "flare_embers" ]       = "fire/fx_fire_embers_rubble_10x10";
	level._effect[ "flare_smoke" ]        = "smoke/fx_smk_line_25_black";

	// Hoguera de neumaticos (tools/entorno/place_ambientacion.py)
	level._effect[ "tyre_fire" ]          = "fire/fx_fire_ground_rubble_50x50";

	// Fase 3 ambientacion estilo The Giant (tools/entorno/place_giant_f3.py)
	level._effect[ "water_drip_phys" ]    = "water/fx_water_drip_point_1x1_physics";
	level._effect[ "water_drip_slow" ]    = "water/fx_water_drip_point_slow";
	level._effect[ "dust_motes_lamp" ]    = "dlc0/factory/fx_dust_motes_tinhat_factory";
	level._effect[ "dust_fall_sm" ]       = "dlc0/factory/fx_dust_fall_sm_factory";
	level._effect[ "elec_sparks_sm" ]     = "electric/fx_elec_sparks_sm_int_factory_zmb";
	level._effect[ "elec_sparks_wind" ]   = "electric/fx_elec_sparks_burst_sm_physx_wind";
	level._effect[ "barrel_fire_light" ]  = "light/fx_light_barrel_fire_factory_zmb";
	level._effect[ "embers_blowing" ]     = "fire/fx_embers_ground_blowing_sm";
	level._effect[ "ash_float" ]          = "debris/fx_debris_ash_float_lg";
	level._effect[ "rubble_smoke" ]       = "dlc0/factory/fx_smk_ground_rubble_50x50_factory";

	level thread watch_blood_moon();
}

function __main__()
{
	level thread spawn_kart_engine_fx();
	level thread spawn_ambient_road_fx();
}

function private spawn_kart_engine_fx()
{
	// Los FX en tag son eventos de un solo envio: si se lanzan durante la carga
	// (antes de que los clientes esten dentro) se pierden. Esperamos a que acabe
	// la pantalla negra inicial, cuando todos los jugadores ya estan conectados.
	// __main__ puede correr antes de que _zm cree el flag: esperar a que exista.
	while ( !level flag::exists( "initial_blackscreen_passed" ) )
	{
		wait( 0.05 );
	}
	level flag::wait_till( "initial_blackscreen_passed" );

	a_structs = struct::get_array( "kart_engine_fx", "targetname" );
	if ( !isdefined( a_structs ) || a_structs.size == 0 )
	{
		return;
	}

	// Primero se crean todos los anclajes y se espera un frame de red: si se
	// llama a PlayFXOnTag en el mismo frame del Spawn, el cliente aun no conoce
	// la entidad y el FX puede no verse nunca.
	a_anchors = [];
	foreach ( s_fx in a_structs )
	{
		e_anchor = Spawn( "script_model", s_fx.origin );
		if ( !isdefined( e_anchor ) )
		{
			continue;
		}
		e_anchor SetModel( "tag_origin" );
		e_anchor.montecalo_fx_struct = s_fx;
		a_anchors[ a_anchors.size ] = e_anchor;
	}

	util::wait_network_frame();

	foreach ( e_anchor in a_anchors )
	{
		s_fx = e_anchor.montecalo_fx_struct;
		PlayFXOnTag( level._effect[ "kart_engine_smoke" ], e_anchor, "tag_origin" );
		if ( isdefined( s_fx.script_string ) && s_fx.script_string == "fire" )
		{
			PlayFXOnTag( level._effect[ "kart_engine_fire" ], e_anchor, "tag_origin" );
			PlayFXOnTag( level._effect[ "kart_engine_embers" ], e_anchor, "tag_origin" );
		}
	}
}

function private spawn_ambient_road_fx()
{
	while ( !level flag::exists( "initial_blackscreen_passed" ) )
	{
		wait( 0.05 );
	}
	level flag::wait_till( "initial_blackscreen_passed" );

	a_structs = struct::get_array( "montecalo_ambient_fx", "targetname" );
	if ( !isdefined( a_structs ) || a_structs.size == 0 )
	{
		return;
	}

	a_anchors = [];
	foreach ( s_fx in a_structs )
	{
		if ( !isdefined( s_fx.script_string ) || !isdefined( level._effect[ s_fx.script_string ] ) )
		{
			continue;
		}
		e_anchor = Spawn( "script_model", s_fx.origin );
		if ( !isdefined( e_anchor ) )
		{
			continue;
		}
		if ( isdefined( s_fx.angles ) )
		{
			e_anchor.angles = s_fx.angles;
		}
		e_anchor SetModel( "tag_origin" );
		e_anchor.montecalo_fx_key = s_fx.script_string;
		a_anchors[ a_anchors.size ] = e_anchor;
	}

	util::wait_network_frame();

	foreach ( e_anchor in a_anchors )
	{
		PlayFXOnTag( level._effect[ e_anchor.montecalo_fx_key ], e_anchor, "tag_origin" );
	}
}

function private watch_blood_moon()
{
	while ( true )
	{
		level waittill( "montecalo_blood_moon_start" );
		level clientfield::set( "montecalo_blood_moon", 1 );

		level waittill( "montecalo_blood_moon_end" );
		level clientfield::set( "montecalo_blood_moon", 0 );
	}
}

// n_id: 1..63. Valores fuera de rango se ignoran. Llamar con "thread" (espera 0.1 s).
function crystal_break( n_id )
{
	if ( n_id < 1 || n_id > 63 )
	{
		return;
	}

	// Si dos cristales se rompen en el mismo frame con el mismo id, el cliente no
	// ve el cambio; reseteamos primero a 0 para forzar el callback.
	level clientfield::set( "montecalo_crystal_hit", 0 );
	wait( 0.1 );
	level clientfield::set( "montecalo_crystal_hit", n_id );
}

function trap_state( b_active )
{
	if ( b_active )
	{
		level clientfield::set( "montecalo_trap_active", 1 );
	}
	else
	{
		level clientfield::set( "montecalo_trap_active", 0 );
	}
}

// 0 = reposo, 1 = aguante en curso, 2 = extraccion con exito, 3 = helicoptero de rescate posado
function exfil_state( n_state )
{
	level clientfield::set( "montecalo_exfil_state", n_state );

	// FX de servidor de la Zona 5 (_zm_montecalo_carretera.gsc): bengalas y polvo del rotor
	level notify( "montecalo_exfil_state", n_state );
}
