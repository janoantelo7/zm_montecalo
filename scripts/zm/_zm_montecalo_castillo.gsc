#using scripts\codescripts\struct;
#using scripts\shared\callbacks_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_magicbox;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_weapons;
#using scripts\zm\_zm_montecalo_util;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_castillo;

#define CASTLE_X                    -9000 // Al oeste de esta X es el castillo; al este, el circuito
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
// CASTILLO DE VIMIANZO - Patio del Pack-a-Punch y compra de la Thundergun
//
// Solo se llega con el teletransportador (_zm_montecalo_teleporter.gsc), que llama a
// enter_castle() y leave_castle(). Aqui no salen zombis, perros ni El Piloto: siguen
// saliendo en el circuito y no persiguen a quien esta en el castillo.
//
// Cuelga de la pared de la torre, en el patio, desde el principio de la partida.
// Es el unico sitio donde se consigue: remove_gun_from_box() la quita de la caja.
//
// El Pack-a-Punch, la silueta de tiza y los script_struct los pone tools/entorno/place_castillo.py.
//*****************************************************************************

function init()
{
	// Nadie muere por estar en un rincon del castillo que quede fuera de su info_volume
	level.player_out_of_playable_area_monitor_callback = &out_of_area_can_kill;
	callback::on_spawned( &leave_castle );

	level thread gun_wall_main();
}

//*****************************************************************************
// QUIEN ESTA EN EL CASTILLO
//*****************************************************************************

function is_castle_side( v_origin )
{
	return v_origin[0] < CASTLE_X;
}

// self = jugador. Los zombis dejan de perseguirlo.
function enter_castle()
{
	if ( !IS_TRUE( self.montecalo_in_castle ) )
	{
		self.montecalo_in_castle = true;
		self zm_utility::increment_ignoreme();
	}
}

// self = jugador. Se puede llamar mas de una vez.
function leave_castle()
{
	if ( IS_TRUE( self.montecalo_in_castle ) )
	{
		self.montecalo_in_castle = undefined;
		self zm_utility::decrement_ignoreme();
	}
}

// Jugadores del circuito a los que se puede perseguir. Si estan todos abatidos, los abatidos.
function get_circuit_players()
{
	a_standing = [];
	a_down = [];
	foreach ( e_player in GetPlayers() )
	{
		if ( !isdefined( e_player ) || e_player.sessionstate != "playing" || is_castle_side( e_player.origin ) )
		{
			continue;
		}
		if ( zm_utility::is_player_valid( e_player ) )
		{
			a_standing[ a_standing.size ] = e_player;
		}
		else
		{
			a_down[ a_down.size ] = e_player;
		}
	}

	if ( a_standing.size > 0 )
	{
		return a_standing;
	}
	return a_down;
}

// self = jugador. false = no matarlo
function private out_of_area_can_kill()
{
	return !is_castle_side( self.origin );
}

//*****************************************************************************
// THUNDERGUN
//*****************************************************************************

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
