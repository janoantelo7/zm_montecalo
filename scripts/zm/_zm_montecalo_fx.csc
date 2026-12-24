#using scripts\codescripts\struct;
#using scripts\shared\audio_shared;
#using scripts\shared\clientfield_shared;
#using scripts\shared\exploder_shared;
#using scripts\shared\system_shared;
#using scripts\shared\util_shared;

#insert scripts\shared\shared.gsh;
#insert scripts\shared\version.gsh;

#precache( "client_fx", "smoke/fx_smk_line_25_black" );
#precache( "client_fx", "fire/fx_fire_barrel_30x30" );
#precache( "client_fx", "fire/fx_fire_barrel_embers_30x30" );
#precache( "client_fx", "fog/fx_fog_ground_flat_rolling_slow_sm" );
#precache( "client_fx", "fog/fx_fog_ground_light_wind_150x150" );
#precache( "client_fx", "dlc0/factory/fx_fog_ground_light_md_factory" );
#precache( "client_fx", "dlc0/factory/fx_dust_motes_150x150_factory" );
#precache( "client_fx", "animals/fx_moth_light_source_white" );
#precache( "client_fx", "fire/fx_fire_embers_rubble_10x10" );
#precache( "client_fx", "fire/fx_fire_ground_rubble_50x50" );
#precache( "client_fx", "water/fx_water_drip_point_1x1_physics" );
#precache( "client_fx", "water/fx_water_drip_point_slow" );
#precache( "client_fx", "dlc0/factory/fx_dust_motes_tinhat_factory" );
#precache( "client_fx", "dlc0/factory/fx_dust_fall_sm_factory" );
#precache( "client_fx", "electric/fx_elec_sparks_sm_int_factory_zmb" );
#precache( "client_fx", "electric/fx_elec_sparks_burst_sm_physx_wind" );
#precache( "client_fx", "light/fx_light_barrel_fire_factory_zmb" );
#precache( "client_fx", "fire/fx_embers_ground_blowing_sm" );
#precache( "client_fx", "debris/fx_debris_ash_float_lg" );
#precache( "client_fx", "dlc0/factory/fx_smk_ground_rubble_50x50_factory" );

#namespace zm_montecalo_fx;

//*****************************************************************************
// FX (lado cliente) - Luna de Sangre, relampagos y feedback audiovisual
//
// FX y sonido de ambiente: se leen los script_struct del mapa y se lanzan aqui,
// en el cliente, sin gastar entidades de servidor:
//   kart_engine_fx        humo (y fuego con script_string "fire") de los karts
//   montecalo_ambient_fx  script_string = clave de register_ambient_fx()
//   mc_snd_emitter        script_sound = alias en bucle; script_string "power" =
//                         solo con electricidad; "oneshot" = suelto cada 12-35 s
//*****************************************************************************

// Bancos de niebla (bitmask). El banco 2 debe definirse en la niebla del mapa.
#define montecalo_FOG_BANK_NORMAL     1
#define montecalo_FOG_BANK_BLOOD_MOON 2

#define montecalo_EXP_EXFIL           "fx_montecalo_exfil_flares"
#define montecalo_EXP_EXFIL_LANDING   "fx_montecalo_exfil_landing"

// Indices del cielo Ukko (worldspawn "vsky" "zm_factory_lightning_ukko"), como en zm_giant.csc
#define montecalo_SKY_OFF     1
#define montecalo_SKY_FLASH_A 3
#define montecalo_SKY_FLASH_B 4

function autoexec __init__sytem__()
{
	system::register( "zm_montecalo_fx", &__init__, &__main__, undefined );
}

function __init__()
{
	// Mismo orden y bits que _zm_montecalo_fx.gsc
	clientfield::register( "world", "montecalo_blood_moon",  VERSION_SHIP, 1, "int", &cb_blood_moon,  false, false );
	clientfield::register( "world", "montecalo_crystal_hit", VERSION_SHIP, 6, "int", &cb_crystal_hit, false, false );
	clientfield::register( "world", "montecalo_trap_active", VERSION_SHIP, 1, "int", &cb_trap_active, false, false );
	clientfield::register( "world", "montecalo_exfil_state", VERSION_SHIP, 2, "int", &cb_exfil_state, false, false );
	clientfield::register( "world", "montecalo_power", VERSION_SHIP, 1, "int", &cb_power, false, false );

	register_ambient_fx();

	level.montecalo_blood_moon_cl = false;
	level.montecalo_power_cl = false;
}

function __main__()
{
	level thread lightning_think();
	level thread start_ambience();
}

function private register_ambient_fx()
{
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
}

//*****************************************************************************
// AMBIENTE
//*****************************************************************************

function private start_ambience()
{
	util::waitforclient( 0 );
	wait( 1 );

	foreach ( s_fx in struct::get_array( "kart_engine_fx", "targetname" ) )
	{
		play_ambient_fx( s_fx, "kart_engine_smoke" );
		if ( isdefined( s_fx.script_string ) && s_fx.script_string == "fire" )
		{
			play_ambient_fx( s_fx, "kart_engine_fire" );
			play_ambient_fx( s_fx, "kart_engine_embers" );
		}
	}

	foreach ( s_fx in struct::get_array( "montecalo_ambient_fx", "targetname" ) )
	{
		if ( isdefined( s_fx.script_string ) && isdefined( level._effect[ s_fx.script_string ] ) )
		{
			play_ambient_fx( s_fx, s_fx.script_string );
		}
	}

	foreach ( s_snd in struct::get_array( "mc_snd_emitter", "targetname" ) )
	{
		if ( isdefined( s_snd.script_sound ) )
		{
			s_snd thread sound_emitter_think();
		}
	}
}

function private play_ambient_fx( s_fx, str_key )
{
	v_angles = ( 0, 0, 0 );
	if ( isdefined( s_fx.angles ) )
	{
		v_angles = s_fx.angles;
	}

	for ( i = 0; i < GetLocalPlayers().size; i++ )
	{
		PlayFX( i, level._effect[ str_key ], s_fx.origin, AnglesToForward( v_angles ), AnglesToUp( v_angles ) );
	}
}

// self = script_struct
function private sound_emitter_think()
{
	if ( isdefined( self.script_string ) && self.script_string == "oneshot" )
	{
		while ( true )
		{
			wait( RandomFloatRange( 12.0, 35.0 ) );
			PlaySound( 0, self.script_sound, self.origin );
		}
	}

	if ( isdefined( self.script_string ) && self.script_string == "power" )
	{
		while ( !level.montecalo_power_cl )
		{
			wait( 0.25 );
		}
	}

	audio::playloopat( self.script_sound, self.origin );
}

function cb_power( n_local_client, n_old, n_new, b_new_ent, b_initial_snap, str_field, b_was_timejump )
{
	level.montecalo_power_cl = ( n_new == 1 );
}

//*****************************************************************************
// LUNA DE SANGRE
//*****************************************************************************

function cb_blood_moon( n_local_client, n_old, n_new, b_new_ent, b_initial_snap, str_field, b_was_timejump )
{
	if ( n_new == 1 )
	{
		level.montecalo_blood_moon_cl = true;
		SetWorldFogActiveBank( n_local_client, montecalo_FOG_BANK_BLOOD_MOON );
		SetLitFogBank( n_local_client, -1, 1, -1 );
	}
	else
	{
		level.montecalo_blood_moon_cl = false;
		SetWorldFogActiveBank( n_local_client, montecalo_FOG_BANK_NORMAL );
		SetLitFogBank( n_local_client, -1, 0, -1 );
	}
}

// Relampagos: raros en rondas normales, frecuentes durante la Luna de Sangre.
function private lightning_think()
{
	util::waitforclient( 0 );

	while ( true )
	{
		if ( level.montecalo_blood_moon_cl )
		{
			wait( RandomFloatRange( 3.0, 8.0 ) );
		}
		else
		{
			wait( RandomFloatRange( 18.0, 40.0 ) );
		}

		lightning_strike();
	}
}

// Mismo parpadeo que zm_giant.csc: el trueno se oye un instante antes
function private lightning_strike()
{
	PlaySound( 0, "mc_amb_thunder", ( 0, 0, 0 ) );
	wait( 0.02 );
	set_sky( montecalo_SKY_FLASH_A );
	wait( 0.15 );
	set_sky( montecalo_SKY_OFF );
	wait( 0.1 );
	set_sky( montecalo_SKY_FLASH_B );
	wait( 0.1 );
	set_sky( montecalo_SKY_FLASH_A );
	wait( 0.25 );
	set_sky( montecalo_SKY_OFF );
	wait( 0.15 );
	set_sky( montecalo_SKY_FLASH_A );
	wait( 0.15 );
	set_sky( montecalo_SKY_OFF );
}

function private set_sky( n_index )
{
	for ( i = 0; i < GetLocalPlayers().size; i++ )
	{
		SetUkkoScriptIndex( i, n_index, 1 );
	}
}

//*****************************************************************************
// COPAS PISTON (antes cristales de Eter)
//*****************************************************************************

function cb_crystal_hit( n_local_client, n_old, n_new, b_new_ent, b_initial_snap, str_field, b_was_timejump )
{
	if ( n_new < 1 || b_initial_snap )
	{
		return;
	}

	// El FX lo lanza el servidor (_zm_montecalo_crystals.gsc) donde estaba la copa
	shake_local( n_local_client, 0.25, 0.6 );
}

//*****************************************************************************
// TRAMPA ELECTRICA
//*****************************************************************************

function cb_trap_active( n_local_client, n_old, n_new, b_new_ent, b_initial_snap, str_field, b_was_timejump )
{
	if ( n_new == 1 )
	{
		// Arcos, chispas y fuego: _zm_montecalo_traps.gsc
		shake_local( n_local_client, 0.15, 1.0 );
	}
}

//*****************************************************************************
// EXTRACCION EN HELICOPTERO
//*****************************************************************************

function cb_exfil_state( n_local_client, n_old, n_new, b_new_ent, b_initial_snap, str_field, b_was_timejump )
{
	// 0 reposo, 1 aguante, 2 exito, 3 helicoptero de rescate posado
	if ( n_new == 1 )
	{
		exploder::exploder( montecalo_EXP_EXFIL );
	}
	else if ( n_new == 3 )
	{
		exploder::exploder( montecalo_EXP_EXFIL );
		exploder::exploder( montecalo_EXP_EXFIL_LANDING );
		shake_local( n_local_client, 0.2, 2.0 );
	}
	else if ( n_new == 2 )
	{
		exploder::stop_exploder( montecalo_EXP_EXFIL_LANDING );
		shake_local( n_local_client, 0.4, 3.0 );
	}
	else
	{
		exploder::stop_exploder( montecalo_EXP_EXFIL );
		exploder::stop_exploder( montecalo_EXP_EXFIL_LANDING );
	}
}

//*****************************************************************************
// UTILIDADES
//*****************************************************************************

function private shake_local( n_local_client, n_scale, n_duration )
{
	e_player = GetLocalPlayer( n_local_client );
	if ( isdefined( e_player ) )
	{
		e_player Earthquake( n_scale, n_duration, e_player.origin, 128 );
	}
}
