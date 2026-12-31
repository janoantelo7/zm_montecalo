#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\laststand_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_magicbox;
#using scripts\zm\_zm_perks;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_util;

#insert scripts\shared\shared.gsh;

#precache( "model", "mc_prop_wunderfizz_on" );
#precache( "fx", "electric/fx_elec_sparks_burst_sm_circuit_os" );
#precache( "fx", "electric/fx_elec_sparks_burst_xlg_os" );

#namespace zm_montecalo_wunderfizz;

#define WFIZZ_TARGETNAME   "mc_wunderfizz"            // script_model de la maquina
#define WFIZZ_MODEL_ON     "mc_prop_wunderfizz_on"
#define WFIZZ_COST         1500

#define WFIZZ_STEP         0.2                        // segundos que se ve cada botella al girar
#define WFIZZ_STEPS        18                         // cambios de botella antes de parar
#define WFIZZ_GRAB_TIME    10                         // segundos para coger la bebida
#define WFIZZ_COOLDOWN     2

// Medidas del modelo (gen_wunderfizz.py): el frente mira a -Y
#define WFIZZ_BOTTLE_FWD   19                         // la botella, justo delante del hueco
#define WFIZZ_BOTTLE_Z     46
#define WFIZZ_TRIG_FWD     40
#define WFIZZ_TRIG_RADIUS  44
#define WFIZZ_TRIG_HEIGHT  72
#define WFIZZ_ORB_Z        103

#define WFIZZ_FX_SMALL     "electric/fx_elec_sparks_burst_sm_circuit_os"
#define WFIZZ_FX_BIG       "electric/fx_elec_sparks_burst_xlg_os"

//*****************************************************************************
// WUNDERFIZZ - Maquina de bebidas aleatorias
//
// Las Mod Tools traen el script de la Wunderfizz de serie (_zm_perk_random), pero no
// su modelo ni su prefab, asi que esta es propia. Con la electricidad se enciende y,
// por 1500 puntos, da una bebida al azar de las que el jugador no tiene. Solo la puede
// coger quien la ha pagado y dispone de 10 segundos.
//
// Salen todas las perks cargadas en zm_montecalo.gsc: las que tienen maquina en el
// mapa y las tres que solo se consiguen aqui (Deadshot, Widow's Wine, Electric Cherry).
//
// Radiant: script_model con targetname "mc_wunderfizz" (place_perk_nooks.py).
// Uso: llamar a zm_montecalo_wunderfizz::init() DESPUES de zm_montecalo_perks::init().
//*****************************************************************************

function init()
{
	level._effect[ "mc_wfizz_small" ] = WFIZZ_FX_SMALL;
	level._effect[ "mc_wfizz_big" ] = WFIZZ_FX_BIG;

	level thread machine_think();
}

function private machine_think()
{
	level endon( "end_game" );

	while ( !level flag::exists( "initial_blackscreen_passed" ) )
	{
		wait( 0.05 );
	}
	level flag::wait_till( "initial_blackscreen_passed" );

	e_machine = GetEnt( WFIZZ_TARGETNAME, "targetname" );
	if ( !isdefined( e_machine ) )
	{
		zm_montecalo_util::log( "[Wunderfizz] ", "No hay script_model '" + WFIZZ_TARGETNAME + "' en el mapa" );
		return;
	}

	// El frente del modelo es -Y, que con su giro coincide con "la derecha"
	e_machine.v_front = AnglesToRight( e_machine.angles );
	v_trig = e_machine.origin + VectorScale( e_machine.v_front, WFIZZ_TRIG_FWD );
	e_trig = zm_montecalo_util::spawn_use_trigger( v_trig, WFIZZ_TRIG_RADIUS, WFIZZ_TRIG_HEIGHT, &"ZOMBIE_NEED_POWER" );

	level flag::wait_till( "power_on" );

	e_machine SetModel( WFIZZ_MODEL_ON );
	e_machine sparks( "mc_wfizz_big" );
	e_machine PlaySound( "zmb_perks_power_on" );

	while ( true )
	{
		e_trig SetVisibleToAll();
		e_trig SetHintString( "Pulsa ^3&&1^7 para una bebida al azar [Coste: " + WFIZZ_COST + "]" );

		e_trig waittill( "trigger", e_player );

		if ( !can_use( e_player ) )
		{
			wait( 0.1 );
			continue;
		}

		if ( get_available_perks( e_player ).size == 0 )
		{
			e_machine PlaySound( "evt_perk_deny" );
			e_trig SetHintString( "Ya tienes todas las bebidas" );
			wait( 2 );
			continue;
		}

		if ( !zm_montecalo_util::try_buy( e_player, WFIZZ_COST ) )
		{
			wait( 0.5 );
			continue;
		}

		e_trig SetInvisibleToAll();
		e_machine serve( e_trig, e_player );
		wait( WFIZZ_COOLDOWN );
	}
}

// Un servicio completo: gira las botellas, para en una y espera al comprador.
// self = maquina
function private serve( e_trig, e_player )
{
	v_bottle = self.origin + VectorScale( self.v_front, WFIZZ_BOTTLE_FWD ) + ( 0, 0, WFIZZ_BOTTLE_Z );
	e_bottle = Spawn( "script_model", v_bottle );
	e_bottle.angles = self.angles;

	self sparks( "mc_wfizz_big" );
	self PlaySound( "zmb_rand_perk_start" );
	self PlayLoopSound( "zmb_rand_perk_loop", 0.5 );

	str_perk = undefined;
	for ( i = 0; i < WFIZZ_STEPS; i++ )
	{
		// Se vuelve a mirar en cada paso: el comprador puede ganar una perk mientras gira
		str_next = pick_perk( e_player, str_perk );
		if ( isdefined( str_next ) )
		{
			str_perk = str_next;
			e_bottle SetModel( GetWeaponModel( level._custom_perks[ str_perk ].perk_bottle_weapon ) );
		}

		if ( i % 5 == 0 )
		{
			self sparks( "mc_wfizz_small" );
		}
		wait( WFIZZ_STEP );
	}

	self StopLoopSound( 0.5 );
	self PlaySound( "zmb_rand_perk_bottle" );
	self sparks( "mc_wfizz_small" );

	if ( isdefined( str_perk ) && isdefined( e_player ) )
	{
		e_bottle RotateYaw( 360, WFIZZ_GRAB_TIME );
		self wait_for_grab( e_trig, e_player, str_perk );
	}

	e_trig SetInvisibleToAll();
	self PlaySound( "zmb_rand_perk_stop" );
	e_bottle Delete();
}

// Deja coger la botella solo al comprador. self = maquina
function private wait_for_grab( e_trig, e_player, str_perk )
{
	e_trig SetHintString( "Pulsa ^3&&1^7 para coger " + get_perk_name( str_perk ) );
	e_trig SetVisibleToPlayer( e_player );
	e_trig thread grab_timeout();

	while ( true )
	{
		e_trig waittill( "trigger", e_user );

		// Sin jugador: se ha acabado el tiempo
		if ( !isdefined( e_user ) || !isdefined( e_player ) )
		{
			e_trig notify( "mc_wfizz_grabbed" );
			return;
		}

		if ( e_user != e_player || !can_use( e_player ) )
		{
			continue;
		}

		e_trig notify( "mc_wfizz_grabbed" );

		// Ha conseguido esa misma bebida por otro lado mientras esperaba: se le devuelven los puntos
		if ( e_player HasPerk( str_perk ) || e_player zm_perks::has_perk_paused( str_perk ) )
		{
			e_player zm_score::add_to_player_score( WFIZZ_COST );
			return;
		}

		e_player thread drink( str_perk );
		return;
	}
}

function private grab_timeout()
{
	self endon( "death" );
	self endon( "mc_wfizz_grabbed" );

	wait( WFIZZ_GRAB_TIME );
	self notify( "trigger", undefined );
}

// Igual que las maquinas de serie (zm_perks::vending_trigger_post_think). self = jugador
function private drink( str_perk )
{
	self endon( "disconnect" );
	self endon( "end_game" );
	self endon( "perk_abort_drinking" );

	self notify( "perk_purchased", str_perk );

	w_original = self zm_perks::perk_give_bottle_begin( str_perk );
	str_result = self util::waittill_any_return( "fake_death", "death", "player_downed", "weapon_change_complete", "perk_abort_drinking", "disconnect" );

	if ( str_result == "weapon_change_complete" )
	{
		self thread zm_perks::wait_give_perk( str_perk, true );
	}

	self zm_perks::perk_give_bottle_end( w_original, str_perk );

	if ( self laststand::player_is_in_laststand() || IS_TRUE( self.intermission ) )
	{
		return;
	}

	self notify( "burp" );
}

//*****************************************************************************
// ELECCION DE LA BEBIDA
//*****************************************************************************

function private can_use( e_player )
{
	if ( !isdefined( e_player ) || !zm_utility::is_player_valid( e_player ) )
	{
		return false;
	}
	if ( !e_player zm_magicbox::can_buy_weapon() )
	{
		return false;
	}
	if ( e_player IsThrowingGrenade() || e_player IsSwitchingWeapons() )
	{
		return false;
	}
	return e_player zm_utility::can_player_purchase_perk();
}

// Perks que el jugador no tiene y cuya botella existe en el juego
function private get_available_perks( e_player )
{
	a_perks = [];
	foreach ( str_perk in GetArrayKeys( level._custom_perks ) )
	{
		w_bottle = level._custom_perks[ str_perk ].perk_bottle_weapon;
		if ( !isdefined( w_bottle ) || w_bottle == level.weaponNone )
		{
			continue;
		}
		if ( e_player HasPerk( str_perk ) || e_player zm_perks::has_perk_paused( str_perk ) )
		{
			continue;
		}
		// En solitario Quick Revive solo se puede usar tres veces, tambien desde aqui
		if ( str_perk == "specialty_quickrevive" && solo_revives_spent() )
		{
			continue;
		}
		a_perks[ a_perks.size ] = str_perk;
	}
	return a_perks;
}

function private solo_revives_spent()
{
	if ( !zm_perks::use_solo_revive() )
	{
		return false;
	}
	return isdefined( level.solo_lives_given ) && level.solo_lives_given >= 3;
}

// Perk al azar entre las que faltan, distinta de la que se esta viendo si hay mas de una.
function private pick_perk( e_player, str_current )
{
	if ( !isdefined( e_player ) )
	{
		return undefined;
	}

	a_perks = get_available_perks( e_player );
	if ( a_perks.size > 1 && isdefined( str_current ) )
	{
		ArrayRemoveValue( a_perks, str_current );
	}
	if ( a_perks.size == 0 )
	{
		return undefined;
	}
	return array::random( a_perks );
}

function private get_perk_name( str_perk )
{
	switch ( str_perk )
	{
		case "specialty_quickrevive":
			return "Quick Revive";
		case "specialty_armorvest":
			return "Juggernog";
		case "specialty_fastreload":
			return "Speed Cola";
		case "specialty_doubletap2":
			return "Double Tap 2";
		case "specialty_staminup":
			return "Stamin-Up";
		case "specialty_additionalprimaryweapon":
			return "Mule Kick";
		case "specialty_deadshot":
			return "Deadshot";
		case "specialty_widowswine":
			return "Widow's Wine";
		case "specialty_electriccherry":
			return "Electric Cherry";
		default:
			return "la bebida";
	}
}

// Chispas en la bola de cristal. self = maquina
function private sparks( str_fx )
{
	PlayFX( level._effect[ str_fx ], self.origin + ( 0, 0, WFIZZ_ORB_Z ) );
}
