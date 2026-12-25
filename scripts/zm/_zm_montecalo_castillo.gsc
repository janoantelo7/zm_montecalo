#using scripts\codescripts\struct;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_magicbox;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_weapons;
#using scripts\zm\_zm_montecalo_util;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_castillo;

#define CASTLE_GUN_WEAPON           "thundergun"
#define CASTLE_GUN_WEAPON_UPGRADED  "thundergun_upgraded"
#define CASTLE_GUN_COST             5000
#define CASTLE_GUN_AMMO_COST        2500
#define CASTLE_GUN_AMMO_COST_PAP    4500
#define CASTLE_GUN_STRUCT           "castillo_thundergun"  // script_struct: sitio del arma
#define CASTLE_GUN_REACH            40    // El trigger queda delante de la pared
#define CASTLE_GUN_TRIGGER_RADIUS   40
#define CASTLE_GUN_TRIGGER_HEIGHT   72

//*****************************************************************************
// CASTILLO DE VIMIANZO - Compra de la Thundergun
//
// Cuelga de la pared de la torre, en el patio, desde el principio de la partida.
// Es el unico sitio donde se consigue: remove_gun_from_box() la quita de la caja.
//
// La silueta de tiza y el script_struct los pone tools/entorno/place_castillo_zombis.py.
// Los zombis del castillo se reparten en _zm_montecalo_cleanup.gsc.
//*****************************************************************************

function init()
{
	level thread gun_wall_main();
}

// Llamar despues de cargar la tabla de armas. Para dejarla tambien en la caja
// basta con quitar la llamada en zm_montecalo.gsc (custom_add_weapons).
function remove_gun_from_box()
{
	w_gun = GetWeapon( CASTLE_GUN_WEAPON );
	if ( isdefined( level.zombie_weapons ) && isdefined( level.zombie_weapons[ w_gun ] ) )
	{
		level.zombie_weapons[ w_gun ].is_in_box = false;
	}
}

function private gun_wall_main()
{
	level endon( "end_game" );

	while ( !level flag::exists( "initial_blackscreen_passed" ) )
	{
		wait( 0.05 );
	}
	level flag::wait_till( "initial_blackscreen_passed" );

	s_gun = struct::get( CASTLE_GUN_STRUCT, "targetname" );
	if ( !isdefined( s_gun ) )
	{
		zm_montecalo_util::log( "[Castillo] ", "No hay script_struct '" + CASTLE_GUN_STRUCT + "': sin Thundergun" );
		return;
	}

	w_gun = GetWeapon( CASTLE_GUN_WEAPON );
	zm_utility::spawn_weapon_model( w_gun, undefined, s_gun.origin, s_gun.angles, undefined );

	// El arma va paralela a la pared: su izquierda mira hacia el patio
	v_center = s_gun.origin - ( AnglesToRight( s_gun.angles ) * CASTLE_GUN_REACH );
	v_center = v_center - ( 0, 0, CASTLE_GUN_TRIGGER_HEIGHT * 0.5 );
	e_trig = zm_montecalo_util::spawn_use_trigger( v_center, CASTLE_GUN_TRIGGER_RADIUS, CASTLE_GUN_TRIGGER_HEIGHT,
		"Pulsa ^3&&1^7 para Thundergun [Coste: " + CASTLE_GUN_COST + "]  Municion [" + CASTLE_GUN_AMMO_COST + "]  Mejorada [" + CASTLE_GUN_AMMO_COST_PAP + "]" );
	e_trig thread gun_wall_think( w_gun );
}

// self = trigger de compra
function private gun_wall_think( w_gun )
{
	level endon( "end_game" );

	w_gun_upgraded = GetWeapon( CASTLE_GUN_WEAPON_UPGRADED );

	while ( true )
	{
		self waittill( "trigger", e_player );

		if ( !zm_utility::is_player_valid( e_player ) || !e_player zm_magicbox::can_buy_weapon() )
		{
			continue;
		}

		if ( e_player HasWeapon( w_gun_upgraded ) )
		{
			buy_gun_ammo( e_player, w_gun_upgraded, CASTLE_GUN_AMMO_COST_PAP );
		}
		else if ( e_player HasWeapon( w_gun ) )
		{
			buy_gun_ammo( e_player, w_gun, CASTLE_GUN_AMMO_COST );
		}
		else if ( zm_montecalo_util::try_buy( e_player, CASTLE_GUN_COST ) )
		{
			e_player zm_weapons::weapon_give( w_gun );
		}

		// Evita comprar arma y municion con la misma pulsacion
		wait( 0.5 );
	}
}

// ammo_give() devuelve false si ya la lleva llena: en ese caso no se cobra
function private buy_gun_ammo( e_player, w_weapon, n_cost )
{
	if ( e_player.score < n_cost || !e_player zm_weapons::ammo_give( w_weapon ) )
	{
		e_player PlaySound( "zmb_no_cha_ching" );
		return;
	}

	zm_montecalo_util::try_buy( e_player, n_cost );
}
