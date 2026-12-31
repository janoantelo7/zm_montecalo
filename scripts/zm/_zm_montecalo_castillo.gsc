#using scripts\shared\callbacks_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_wallbuys;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_castillo;

#define CASTLE_X                    -9000 // Al oeste de esta X es el castillo; al este, el circuito
#define CASTLE_GUN_WEAPON           "thundergun"
#define CASTLE_GUN_COST             10000
#define CASTLE_GUN_AMMO_COST        5000
#define CASTLE_GUN_AMMO_COST_PAP    9000
#define CASTLE_GUN_STRUCT           "castillo_thundergun"  // script_struct: sitio del arma
#define CASTLE_GUN_UNLOCK_FLAG      "eegg_complete"        // flag del Easter Egg necesario para comprarla

//*****************************************************************************
// CASTILLO DE VIMIANZO - Patio del Pack-a-Punch y compra de la Thundergun
//
// Solo se llega con el teletransportador (_zm_montecalo_teleporter.gsc), que llama a
// enter_castle() y leave_castle(). Aqui no salen zombis, perros ni El Piloto: siguen
// saliendo en el circuito y no persiguen a quien esta en el castillo.
//
// En la pared de la torre, en el patio: solo la silueta hasta completar el Easter
// Egg (flag "eegg_complete"); antes no aparece ninguna opcion de compra.
// La compra es de _zm_montecalo_wallbuys.gsc.
// Es el unico sitio donde se consigue: remove_gun_from_box() la quita de la caja.
//
// El Pack-a-Punch, la silueta de tiza y los script_struct los pone tools/entorno/place_castillo.py.
//*****************************************************************************

function init()
{
	// Nadie muere por estar en un rincon del castillo que quede fuera de su info_volume
	level.player_out_of_playable_area_monitor_callback = &out_of_area_can_kill;
	callback::on_spawned( &leave_castle );

	level thread unlock_castle_gun_after_eegg();
}

function private unlock_castle_gun_after_eegg()
{
	level endon( "end_game" );

	while ( !level flag::exists( CASTLE_GUN_UNLOCK_FLAG ) )
	{
		wait( 0.05 );
	}
	level flag::wait_till( CASTLE_GUN_UNLOCK_FLAG );

	level thread zm_montecalo_wallbuys::sell_gun( CASTLE_GUN_STRUCT, CASTLE_GUN_WEAPON, "Thundergun", CASTLE_GUN_COST, CASTLE_GUN_AMMO_COST, CASTLE_GUN_AMMO_COST_PAP );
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
