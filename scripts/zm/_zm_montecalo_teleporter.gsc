#using scripts\codescripts\struct;
#using scripts\shared\ai\zombie_utility;
#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\hud_util_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_castillo;
#using scripts\zm\_zm_montecalo_util;

#insert scripts\shared\shared.gsh;

#precache( "fx", "dlc0/factory/fx_teleporter_beam_factory" );
#precache( "fx", "dlc0/factory/fx_teleporter_elec_strike_os" );
#precache( "fx", "dlc0/light/fx_light_green_teleporter_controller_factory" );
#precache( "fx", "dlc0/light/fx_light_red_teleporter_controller_factory" );

#namespace zm_montecalo_teleporter;

//*****************************************************************************
// TELEPORTER - Sistema tipo Kino der Toten de doble enlace hacia el Castillo
//
// Flujo clasico (ligado a power_on):
//   1. Antes de power_on: ambos pads muestran "Activa la electricidad primero".
//   2. Tras power_on ("unlinked"): activa el pad de la carpa oeste del Paddock
//      (mc_tp_main_trigger) -> pasa a "linking" (sin limite de tiempo).
//   3. Activa el receptor dentro del Bar (mc_tp_link_trigger) -> queda
//      enlazado ("ready").
//   4. Pulsa E en el pad de la carpa oeste para teletransportar a todos los
//      jugadores cercanos al patio del Castillo de Vimianzo (mc_tp_castle_dest),
//      donde esta el Pack-a-Punch. Alli no hay zombis.
//   5. El reloj fisico de la pared encima del PaP (mc_tp_clock_hand) gira una
//      vuelta completa (360 grados) durante 35 s con tictac en los ultimos 10 s
//      (o salida rapida con mc_tp_exit_trigger). Al acabar todos regresan al pad
//      del Bar (mc_tp_bar_dest) y el sistema entra en enfriamiento de 45 s.
//*****************************************************************************

#define TP_CASTLE_STAY_SEC       35
#define TP_COOLDOWN_SEC         45
#define TP_GROUP_RADIUS         125
#define TP_NUKE_RADIUS          300     // zombis que mueren al salir y al volver (como The Giant)
#define TP_NUKE_MAX             20
#define TP_LOG_PREFIX           "[TELEPORTER] "

function init()
{
	level._effect[ "mc_tp_beam" ]       = "dlc0/factory/fx_teleporter_beam_factory";
	level._effect[ "mc_tp_strike" ]     = "dlc0/factory/fx_teleporter_elec_strike_os";
	level._effect[ "mc_tp_glow_green" ] = "dlc0/light/fx_light_green_teleporter_controller_factory";
	level._effect[ "mc_tp_glow_red" ]   = "dlc0/light/fx_light_red_teleporter_controller_factory";

	level.montecalo_tp_state = "off";
	level.montecalo_tp_castle_remaining = 0;
	level.montecalo_tp_cooldown_remaining = 0;
	level.montecalo_tp_exit_requested = false;
	level.montecalo_tp_anchors = [];

	level thread teleporter_main();
}

function private teleporter_main()
{
	while ( !level flag::exists( "initial_blackscreen_passed" ) )
	{
		wait( 0.05 );
	}
	level flag::wait_till( "initial_blackscreen_passed" );

	e_main = GetEnt( "mc_tp_main_trigger", "targetname" );
	e_link = GetEnt( "mc_tp_link_trigger", "targetname" );
	e_exit = GetEnt( "mc_tp_exit_trigger", "targetname" );

	if ( !isdefined( e_main ) || !isdefined( e_link ) )
	{
		zm_montecalo_util::log( TP_LOG_PREFIX, "Faltan triggers mc_tp_main_trigger / mc_tp_link_trigger" );
		return;
	}

	e_main SetCursorHint( "HINT_ACTIVATE" );
	e_link SetCursorHint( "HINT_ACTIVATE" );
	if ( isdefined( e_exit ) )
	{
		e_exit SetCursorHint( "HINT_ACTIVATE" );
		e_exit SetHintString( "Pulsa ^3&&1^7 para volver al Bar" );
		e_exit thread watch_exit_trigger();
	}

	level.montecalo_tp_main_trig = e_main;
	level.montecalo_tp_link_trig = e_link;
	level.montecalo_tp_exit_trig = e_exit;

	level.montecalo_tp_castle_dests = struct::get_array( "mc_tp_castle_dest", "targetname" );
	level.montecalo_tp_bar_dests   = struct::get_array( "mc_tp_bar_dest", "targetname" );
	level.montecalo_tp_main_fx     = struct::get( "mc_tp_main_fx", "targetname" );
	level.montecalo_tp_link_fx     = struct::get( "mc_tp_link_fx", "targetname" );
	level.montecalo_tp_castle_fx    = struct::get( "mc_tp_castle_fx", "targetname" );
	level.montecalo_tp_clock_hand  = GetEnt( "mc_tp_clock_hand", "targetname" );
	if ( isdefined( level.montecalo_tp_clock_hand ) )
	{
		level.montecalo_tp_clock_base_angles = level.montecalo_tp_clock_hand.angles;
	}

	set_tp_state( "off" );
	level thread watch_main_trigger( e_main );
	level thread watch_link_trigger( e_link );

	level flag::wait_till( "power_on" );
	set_tp_state( "unlinked" );
	zm_montecalo_util::log( TP_LOG_PREFIX, "Electricidad activa: teletransportador listo para enlazar" );
}

function private set_tp_state( str_state )
{
	level.montecalo_tp_state = str_state;

	e_main = level.montecalo_tp_main_trig;
	e_link = level.montecalo_tp_link_trig;

	if ( str_state == "off" )
	{
		if ( isdefined( e_main ) ) { e_main SetHintString( "Activa la electricidad primero" ); }
		if ( isdefined( e_link ) ) { e_link SetHintString( "Activa la electricidad primero" ); }
		level thread update_pad_fx( "red", "red" );
	}
	else if ( str_state == "unlinked" )
	{
		if ( isdefined( e_main ) ) { e_main SetHintString( "Pulsa ^3&&1^7 para iniciar enlace con el Bar" ); }
		if ( isdefined( e_link ) ) { e_link SetHintString( "Inicia primero el enlace en la carpa oeste del Paddock" ); }
		level thread update_pad_fx( "green", "red" );
	}
	else if ( str_state == "linking" )
	{
		if ( isdefined( e_main ) ) { e_main SetHintString( "Activa el receptor dentro del Bar para completar el enlace" ); }
		if ( isdefined( e_link ) ) { e_link SetHintString( "Pulsa ^3&&1^7 para completar el enlace con el PaP" ); }
		level thread update_pad_fx( "green", "green" );
	}
	else if ( str_state == "ready" )
	{
		if ( isdefined( e_main ) ) { e_main SetHintString( "Pulsa ^3&&1^7 para teletransportarte al Castillo" ); }
		if ( isdefined( e_link ) ) { e_link SetHintString( "Teletransportador listo en la carpa oeste del Paddock" ); }
		level thread update_pad_fx( "green", "green" );
	}
	else if ( str_state == "in_castle" )
	{
		if ( isdefined( e_main ) ) { e_main SetHintString( "Castillo ocupado..." ); }
		if ( isdefined( e_link ) ) { e_link SetHintString( "Castillo ocupado..." ); }
		level thread update_pad_fx( "red", "red" );
	}
	else if ( str_state == "cooldown" )
	{
		if ( isdefined( e_main ) ) { e_main SetHintString( "Teletransportador enfriandose..." ); }
		if ( isdefined( e_link ) ) { e_link SetHintString( "Teletransportador enfriandose..." ); }
		level thread update_pad_fx( "red", "red" );
	}
}

function private update_pad_fx( str_main_col, str_link_col )
{
	level notify( "montecalo_tp_fx_update" );
	level endon( "montecalo_tp_fx_update" );

	// Limpiar anclajes previos para evitar acumular FX
	foreach ( e_old in level.montecalo_tp_anchors )
	{
		if ( isdefined( e_old ) )
		{
			e_old Delete();
		}
	}
	level.montecalo_tp_anchors = [];

	a_specs = [];
	if ( isdefined( level.montecalo_tp_main_fx ) )
	{
		a_specs[ a_specs.size ] = array( level.montecalo_tp_main_fx.origin, str_main_col );
	}
	if ( isdefined( level.montecalo_tp_link_fx ) )
	{
		a_specs[ a_specs.size ] = array( level.montecalo_tp_link_fx.origin, str_link_col );
	}
	if ( a_specs.size == 0 )
	{
		return;
	}

	a_created = [];
	foreach ( spec in a_specs )
	{
		e_anchor = Spawn( "script_model", spec[ 0 ] + ( 0, 0, 8 ) );
		if ( isdefined( e_anchor ) )
		{
			e_anchor SetModel( "tag_origin" );
			e_anchor.mc_tp_col = spec[ 1 ];
			a_created[ a_created.size ] = e_anchor;
			level.montecalo_tp_anchors[ level.montecalo_tp_anchors.size ] = e_anchor;
		}
	}

	util::wait_network_frame();

	foreach ( e_anchor in a_created )
	{
		if ( !isdefined( e_anchor ) )
		{
			continue;
		}
		if ( e_anchor.mc_tp_col == "green" )
		{
			PlayFXOnTag( level._effect[ "mc_tp_glow_green" ], e_anchor, "tag_origin" );
		}
		else
		{
			PlayFXOnTag( level._effect[ "mc_tp_glow_red" ], e_anchor, "tag_origin" );
		}
	}
}

function private watch_main_trigger( e_main )
{
	level endon( "end_game" );

	while ( true )
	{
		e_main waittill( "trigger", e_player );

		if ( !isdefined( e_player ) || !IsPlayer( e_player ) || !zm_utility::is_player_valid( e_player ) )
		{
			continue;
		}

		if ( level.montecalo_tp_state == "unlinked" )
		{
			if ( isdefined( level.montecalo_tp_main_fx ) )
			{
				PlaySoundAtPosition( "mc_tp_link_start", level.montecalo_tp_main_fx.origin );
				PlayFX( level._effect[ "mc_tp_strike" ], level.montecalo_tp_main_fx.origin );
			}
			set_tp_state( "linking" );
			IPrintLnBold( "Enlace iniciado! Activa el receptor dentro del Bar" );
			wait( 0.5 );
		}
		else if ( level.montecalo_tp_state == "ready" )
		{
			level thread execute_teleport_to_castle( e_player );
			wait( 1.0 );
		}
		else
		{
			e_player PlaySound( "zmb_no_cha_ching" );
			wait( 0.4 );
		}
	}
}

function private watch_link_trigger( e_link )
{
	level endon( "end_game" );

	while ( true )
	{
		e_link waittill( "trigger", e_player );

		if ( !isdefined( e_player ) || !IsPlayer( e_player ) || !zm_utility::is_player_valid( e_player ) )
		{
			continue;
		}

		if ( level.montecalo_tp_state == "linking" )
		{
			level notify( "montecalo_tp_linked" );
			if ( isdefined( level.montecalo_tp_link_fx ) )
			{
				PlaySoundAtPosition( "mc_tp_link_done", level.montecalo_tp_link_fx.origin );
				PlayFX( level._effect[ "mc_tp_strike" ], level.montecalo_tp_link_fx.origin );
			}
			if ( isdefined( level.montecalo_tp_main_fx ) )
			{
				PlaySoundAtPosition( "mc_tp_link_done", level.montecalo_tp_main_fx.origin );
			}
			set_tp_state( "ready" );
			IPrintLnBold( "Teletransportador enlazado! Usa el pad de la carpa oeste" );
			wait( 0.5 );
		}
		else
		{
			e_player PlaySound( "zmb_no_cha_ching" );
			wait( 0.4 );
		}
	}
}

function private watch_exit_trigger()
{
	level endon( "end_game" );

	while ( true )
	{
		self waittill( "trigger", e_player );

		if ( !isdefined( e_player ) || !IsPlayer( e_player ) || !zm_utility::is_player_valid( e_player ) )
		{
			continue;
		}

		if ( level.montecalo_tp_state == "in_castle" )
		{
			level.montecalo_tp_exit_requested = true;
			level notify( "montecalo_tp_exit_now" );
			wait( 0.5 );
		}
	}
}

function private execute_teleport_to_castle( e_activator )
{
	level endon( "end_game" );

	set_tp_state( "in_castle" );
	level.montecalo_tp_exit_requested = false;

	v_pad = e_activator.origin;
	if ( isdefined( level.montecalo_tp_main_fx ) )
	{
		v_pad = level.montecalo_tp_main_fx.origin;
	}

	PlaySoundAtPosition( "mc_tp_travel", v_pad );
	PlayFX( level._effect[ "mc_tp_beam" ], v_pad );
	PlayFX( level._effect[ "mc_tp_strike" ], v_pad );

	// Seleccionar al activador y cualquier jugador vivo cercano al pad
	a_riders = [];
	foreach ( e_p in GetPlayers() )
	{
		if ( !isdefined( e_p ) || !IsAlive( e_p ) )
		{
			continue;
		}
		if ( e_p == e_activator || Distance( e_p.origin, v_pad ) <= TP_GROUP_RADIUS )
		{
			a_riders[ a_riders.size ] = e_p;
		}
	}

	foreach ( e_p in a_riders )
	{
		e_p thread do_screen_flash( ( 0.72, 0.94, 1.0 ) );
		Earthquake( 0.30, 0.55, e_p.origin, 220 );
	}

	level thread teleport_nuke( v_pad );

	wait( 0.35 );

	n_slot = 0;
	foreach ( e_p in a_riders )
	{
		if ( !isdefined( e_p ) || !IsAlive( e_p ) )
		{
			continue;
		}
		s_dest = pick_dest( level.montecalo_tp_castle_dests, n_slot );
		n_slot++;
		if ( isdefined( s_dest ) )
		{
			e_p SetOrigin( s_dest.origin );
			if ( isdefined( s_dest.angles ) )
			{
				e_p SetPlayerAngles( s_dest.angles );
			}
			e_p zm_montecalo_castillo::enter_castle();
		}
	}

	if ( isdefined( level.montecalo_tp_castle_fx ) )
	{
		PlaySoundAtPosition( "mc_tp_travel", level.montecalo_tp_castle_fx.origin );
		PlayFX( level._effect[ "mc_tp_beam" ], level.montecalo_tp_castle_fx.origin );
	}

	IPrintLnBold( "Castillo de Vimianzo" );

	// Reloj analogico fisico en la pared encima del PaP (giro horario completo en TP_CASTLE_STAY_SEC)
	e_hand = level.montecalo_tp_clock_hand;
	if ( isdefined( e_hand ) )
	{
		if ( isdefined( level.montecalo_tp_clock_base_angles ) )
		{
			e_hand.angles = level.montecalo_tp_clock_base_angles;
		}
		e_hand RotateRoll( -360, TP_CASTLE_STAY_SEC );
	}

	// Permanecer en el castillo hasta que termine la vuelta del reloj o se pulse salir antes
	level.montecalo_tp_castle_remaining = TP_CASTLE_STAY_SEC;
	b_ticking = false;
	while ( level.montecalo_tp_castle_remaining > 0 && !level.montecalo_tp_exit_requested )
	{
		if ( level.montecalo_tp_castle_remaining <= 10 && !b_ticking && isdefined( e_hand ) )
		{
			b_ticking = true;
			e_hand PlayLoopSound( "zmb_perks_packa_ticktock" );
		}
		wait( 1.0 );
		level.montecalo_tp_castle_remaining--;
	}

	if ( isdefined( e_hand ) )
	{
		e_hand StopLoopSound();
		if ( isdefined( level.montecalo_tp_clock_base_angles ) )
		{
			e_hand RotateTo( level.montecalo_tp_clock_base_angles, 0.2 );
		}
	}

	// Limpiar el receptor antes de que lleguen los jugadores
	if ( isdefined( level.montecalo_tp_link_fx ) )
	{
		level thread teleport_nuke( level.montecalo_tp_link_fx.origin );
	}

	// Regresar todos los jugadores del castillo, esten donde esten, al pad del Bar
	if ( isdefined( level.montecalo_tp_castle_fx ) )
	{
		PlaySoundAtPosition( "mc_tp_travel", level.montecalo_tp_castle_fx.origin );
		PlayFX( level._effect[ "mc_tp_strike" ], level.montecalo_tp_castle_fx.origin );
	}

	n_ret = 0;
	foreach ( e_p in GetPlayers() )
	{
		if ( !isdefined( e_p ) )
		{
			continue;
		}
		e_p zm_montecalo_castillo::leave_castle();
		if ( !IsAlive( e_p ) || !zm_montecalo_castillo::is_castle_side( e_p.origin ) )
		{
			continue;
		}
		e_p thread do_screen_flash( ( 1.0, 0.92, 0.72 ) );
		Earthquake( 0.25, 0.45, e_p.origin, 200 );
		s_ret = pick_dest( level.montecalo_tp_bar_dests, n_ret );
		n_ret++;
		if ( isdefined( s_ret ) )
		{
			e_p SetOrigin( s_ret.origin );
			if ( isdefined( s_ret.angles ) )
			{
				e_p SetPlayerAngles( s_ret.angles );
			}
		}
	}

	if ( isdefined( level.montecalo_tp_link_fx ) )
	{
		PlaySoundAtPosition( "mc_tp_travel", level.montecalo_tp_link_fx.origin );
		PlayFX( level._effect[ "mc_tp_beam" ], level.montecalo_tp_link_fx.origin );
	}

	// Enfriamiento antes de permitir un nuevo enlace
	set_tp_state( "cooldown" );
	level.montecalo_tp_cooldown_remaining = TP_COOLDOWN_SEC;
	while ( level.montecalo_tp_cooldown_remaining > 0 )
	{
		wait( 1.0 );
		level.montecalo_tp_cooldown_remaining--;
	}

	set_tp_state( "unlinked" );
	IPrintLnBold( "Teletransportador listo para enlazar en la carpa oeste" );
}

// Mata a los zombis cercanos al pad para que nadie salga o llegue rodeado.
// No afecta al mini-jefe del kart ni da puntos.
function private teleport_nuke( v_origin )
{
	a_zombies = GetAISpeciesArray( level.zombie_team, "all" );
	a_zombies = util::get_array_of_closest( v_origin, a_zombies, undefined, TP_NUKE_MAX, TP_NUKE_RADIUS );

	foreach ( e_zombie in a_zombies )
	{
		if ( !isdefined( e_zombie ) || !IsAlive( e_zombie ) || IS_TRUE( e_zombie.montecalo_is_kart_boss ) )
		{
			continue;
		}
		if ( zm_utility::is_magic_bullet_shield_enabled( e_zombie ) )
		{
			continue;
		}

		if ( !IS_TRUE( e_zombie.isdog ) )
		{
			e_zombie zombie_utility::zombie_head_gib();
		}
		e_zombie DoDamage( e_zombie.health + 666, e_zombie.origin );
		wait( RandomFloatRange( 0.05, 0.1 ) );
	}
}

function private pick_dest( a_dests, n_idx )
{
	if ( !isdefined( a_dests ) || a_dests.size == 0 )
	{
		return undefined;
	}
	return a_dests[ n_idx % a_dests.size ];
}

function private do_screen_flash( v_color )
{
	self endon( "disconnect" );

	hud = NewClientHudElem( self );
	hud.horzAlign = "fullscreen";
	hud.vertAlign = "fullscreen";
	hud.color = v_color;
	hud.alpha = 0.85;
	hud.sort = 1000;
	hud SetShader( "white", 640, 480 );
	hud FadeOverTime( 0.65 );
	hud.alpha = 0;

	wait( 0.70 );
	if ( isdefined( hud ) )
	{
		hud Destroy();
	}
}
