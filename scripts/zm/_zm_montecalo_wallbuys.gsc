#using scripts\codescripts\struct;
#using scripts\shared\flag_shared;
#using scripts\zm\_zm_magicbox;
#using scripts\zm\_zm_unitrigger;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_weapons;
#using scripts\zm\_zm_montecalo_util;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_wallbuys;

#define ICR_STRUCT       "mc_wallbuy_icr"    // script_struct: sitio del arma
#define ICR_COST         1500
#define ICR_AMMO_COST    750
#define ICR_AMMO_PAP     4500

#define GUN_REACH        40                  // El trigger queda delante de la pared
#define GUN_RADIUS       40
#define GUN_HEIGHT       72
#define GUN_FLOOR        56                  // Del arma al suelo

// Zona de compra de las armas que siguen con el sistema de fabrica
#define WALLBUY_WIDTH    64                  // a lo largo de la pared
#define WALLBUY_DEPTH    56                  // hacia el jugador
#define WALLBUY_HEIGHT   72
#define WALLBUY_OFFSET   22                  // del arma al centro de la zona

//*****************************************************************************
// WALLBUYS - Armas de pared con compra propia: ICR-1 y Thundergun
//
// La ICR-1 no se podia comprar con el sistema de fabrica (weapon_upgrade): no salia
// el aviso. Aqui el trigger es un cilindro delante de la pared y no hace falta
// apuntar al arma. El resto de armas de pared siguen con el sistema de fabrica, con
// una zona de compra del mismo tamano en todas (resize_triggers).
//*****************************************************************************

function init()
{
	level thread resize_triggers();
	level thread sell_gun( ICR_STRUCT, "ar_accurate", "ICR-1", ICR_COST, ICR_AMMO_COST, ICR_AMMO_PAP );
}

// Cuelga el arma en su script_struct y la vende. Lanzar con thread.
function sell_gun( str_struct, str_weapon, str_name, n_cost, n_ammo_cost, n_ammo_cost_pap )
{
	level endon( "end_game" );

	while ( !level flag::exists( "initial_blackscreen_passed" ) )
	{
		wait( 0.05 );
	}
	level flag::wait_till( "initial_blackscreen_passed" );

	s_gun = struct::get( str_struct, "targetname" );
	if ( !isdefined( s_gun ) )
	{
		zm_montecalo_util::log( "[Armas] ", "No hay script_struct '" + str_struct + "': sin " + str_name );
		return;
	}

	w_gun = GetWeapon( str_weapon );
	zm_utility::spawn_weapon_model( w_gun, undefined, s_gun.origin, s_gun.angles, undefined );

	// El arma va paralela a la pared: su izquierda mira hacia el jugador
	v_center = s_gun.origin - ( AnglesToRight( s_gun.angles ) * GUN_REACH );
	v_center = v_center - ( 0, 0, GUN_FLOOR );
	e_trig = zm_montecalo_util::spawn_use_trigger( v_center, GUN_RADIUS, GUN_HEIGHT,
		"Pulsa ^3&&1^7 para " + str_name + " [Coste: " + n_cost + "]  Municion [" + n_ammo_cost + "]  Mejorada [" + n_ammo_cost_pap + "]" );
	e_trig thread gun_think( w_gun, GetWeapon( str_weapon + "_upgraded" ), n_cost, n_ammo_cost, n_ammo_cost_pap );
}

// self = trigger de compra
function private gun_think( w_gun, w_gun_upgraded, n_cost, n_ammo_cost, n_ammo_cost_pap )
{
	level endon( "end_game" );

	while ( true )
	{
		self waittill( "trigger", e_player );

		if ( !zm_utility::is_player_valid( e_player ) || !e_player zm_magicbox::can_buy_weapon() )
		{
			continue;
		}

		if ( e_player zm_weapons::has_upgrade( w_gun ) )
		{
			buy_ammo( e_player, w_gun_upgraded, n_ammo_cost_pap );
		}
		else if ( e_player zm_weapons::has_weapon_or_upgrade( w_gun ) )
		{
			buy_ammo( e_player, w_gun, n_ammo_cost );
		}
		else if ( zm_montecalo_util::try_buy( e_player, n_cost ) )
		{
			e_player zm_weapons::weapon_give( w_gun );
		}

		// Evita comprar arma y municion con la misma pulsacion
		wait( 0.5 );
	}
}

// ammo_give() devuelve false si ya la lleva llena: en ese caso no se cobra
function private buy_ammo( e_player, w_weapon, n_cost )
{
	if ( e_player.score < n_cost || !e_player zm_weapons::ammo_give( w_weapon ) )
	{
		e_player PlaySound( "zmb_no_cha_ching" );
		return;
	}

	zm_montecalo_util::try_buy( e_player, n_cost );
}

// _zm_weapons.gsc saca la zona de compra de la caja del modelo alineada con los ejes
// del mapa: en paredes en diagonal sale muy pequena.
function private resize_triggers()
{
	level endon( "end_game" );

	level flag::wait_till( "initial_blackscreen_passed" );

	if ( !isdefined( level._spawned_wallbuys ) )
	{
		return;
	}

	foreach ( s_wallbuy in level._spawned_wallbuys )
	{
		s_stub = s_wallbuy.trigger_stub;
		if ( !isdefined( s_stub ) )
		{
			continue;
		}

		s_stub.script_width = WALLBUY_WIDTH;
		s_stub.script_length = WALLBUY_DEPTH;
		s_stub.script_height = WALLBUY_HEIGHT;
		s_stub.origin = s_wallbuy.origin - AnglesToRight( s_wallbuy.angles ) * WALLBUY_OFFSET;
		s_stub.radius = undefined;          // se recalcula al registrar

		// Sin requisito de angulo: require_look_toward comprueba AnglesToForward
		// (paralelo a la pared), lo que solo permitia comprar mirando de lado.
		s_stub.require_look_at = false;
		s_stub.require_look_toward = false;

		// Dinamico: no depende de en que zona se registro
		zm_unitrigger::reregister_unitrigger_as_dynamic( s_stub );
	}
}
