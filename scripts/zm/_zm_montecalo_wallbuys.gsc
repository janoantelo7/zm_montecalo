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
#define GUN_SLIDE        8                   // El arma sale de la pared al comprarla, como las de fabrica
#define GUN_BUY_DELAY    500                 // ms entre dos compras del mismo jugador

// Que se le ofrece a cada jugador: cada estado tiene su trigger y su texto
#define STATE_BUY        0                   // no la tiene: precio del arma
#define STATE_AMMO       1                   // la tiene: municion
#define STATE_AMMO_PAP   2                   // la tiene mejorada: municion mejorada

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
//
// Igual que las de fabrica: en la pared solo se ve la silueta hasta que alguien compra,
// y cada jugador ve el precio del arma o, si ya la lleva, el de la municion.
//*****************************************************************************

function init()
{
	level thread resize_triggers();
	level thread sell_gun( ICR_STRUCT, "ar_accurate", "ICR-1", ICR_COST, ICR_AMMO_COST, ICR_AMMO_PAP );
}

// Vende el arma en su script_struct. Lanzar con thread.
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

	s_gun.w_gun = GetWeapon( str_weapon );
	s_gun.w_gun_upgraded = GetWeapon( str_weapon + "_upgraded" );
	s_gun.n_cost = n_cost;
	s_gun.n_ammo_cost = n_ammo_cost;
	s_gun.n_ammo_cost_pap = n_ammo_cost_pap;

	// Oculta: hasta la primera compra solo se ve la silueta de la pared
	s_gun.b_shown = false;
	s_gun.e_model = zm_utility::spawn_weapon_model( s_gun.w_gun, undefined, s_gun.origin, s_gun.angles, undefined );
	s_gun.e_model Hide();

	s_gun.a_triggers = [];
	s_gun.a_triggers[ STATE_BUY ] = s_gun spawn_gun_trigger( "Pulsa ^3&&1^7 para " + str_name + " [Coste: " + n_cost + "]" );
	s_gun.a_triggers[ STATE_AMMO ] = s_gun spawn_gun_trigger( "Pulsa ^3&&1^7 para Municion [Coste: " + n_ammo_cost + "]" );
	s_gun.a_triggers[ STATE_AMMO_PAP ] = s_gun spawn_gun_trigger( "Pulsa ^3&&1^7 para Municion mejorada [Coste: " + n_ammo_cost_pap + "]" );

	s_gun thread update_prompts();
}

// self = script_struct del arma
function private spawn_gun_trigger( str_hint )
{
	// El arma va paralela a la pared: su izquierda mira hacia el jugador
	v_center = self.origin - ( AnglesToRight( self.angles ) * GUN_REACH );
	v_center = v_center - ( 0, 0, GUN_FLOOR );

	e_trig = zm_montecalo_util::spawn_use_trigger( v_center, GUN_RADIUS, GUN_HEIGHT, str_hint );
	e_trig SetInvisibleToAll();          // update_prompts() lo ensena a quien toque
	e_trig thread gun_think( self );
	return e_trig;
}

// self = script_struct del arma. Cada jugador ve solo el trigger que le corresponde.
function private update_prompts()
{
	level endon( "end_game" );

	while ( true )
	{
		foreach ( e_player in GetPlayers() )
		{
			b_can_buy = zm_utility::is_player_valid( e_player ) && e_player zm_magicbox::can_buy_weapon();
			n_state = e_player get_gun_state( self.w_gun );

			for ( i = 0; i < self.a_triggers.size; i++ )
			{
				if ( b_can_buy && i == n_state )
				{
					self.a_triggers[ i ] SetVisibleToPlayer( e_player );
				}
				else
				{
					self.a_triggers[ i ] SetInvisibleToPlayer( e_player );
				}
			}
		}

		wait( 0.1 );
	}
}

// self = jugador
function private get_gun_state( w_gun )
{
	if ( self zm_weapons::has_upgrade( w_gun ) )
	{
		return STATE_AMMO_PAP;
	}
	if ( self zm_weapons::has_weapon_or_upgrade( w_gun ) )
	{
		return STATE_AMMO;
	}
	return STATE_BUY;
}

// self = trigger de compra
function private gun_think( s_gun )
{
	level endon( "end_game" );

	while ( true )
	{
		self waittill( "trigger", e_player );

		if ( !zm_utility::is_player_valid( e_player ) || !e_player zm_magicbox::can_buy_weapon() )
		{
			continue;
		}

		// Evita comprar arma y municion con la misma pulsacion (son triggers distintos)
		if ( isdefined( e_player.montecalo_next_wallbuy ) && GetTime() < e_player.montecalo_next_wallbuy )
		{
			continue;
		}
		e_player.montecalo_next_wallbuy = GetTime() + GUN_BUY_DELAY;

		n_state = e_player get_gun_state( s_gun.w_gun );
		if ( n_state == STATE_AMMO_PAP )
		{
			b_bought = buy_ammo( e_player, s_gun.w_gun_upgraded, s_gun.n_ammo_cost_pap );
		}
		else if ( n_state == STATE_AMMO )
		{
			b_bought = buy_ammo( e_player, s_gun.w_gun, s_gun.n_ammo_cost );
		}
		else
		{
			b_bought = zm_montecalo_util::try_buy( e_player, s_gun.n_cost );
			if ( b_bought )
			{
				e_player zm_weapons::weapon_give( s_gun.w_gun );
			}
		}

		if ( b_bought )
		{
			s_gun show_gun();
		}
	}
}

// self = script_struct del arma. Primera compra: el arma sale de la pared y se queda colgada.
function private show_gun()
{
	if ( self.b_shown )
	{
		return;
	}
	self.b_shown = true;

	self.e_model.origin = self.origin + ( AnglesToRight( self.angles ) * GUN_SLIDE );
	self.e_model Show();
	self.e_model PlaySound( "zmb_weap_wall" );
	self.e_model MoveTo( self.origin, 1 );
}

// Devuelve true si compro. ammo_give() devuelve false si ya la lleva llena: en ese caso no se cobra
function private buy_ammo( e_player, w_weapon, n_cost )
{
	if ( e_player.score < n_cost || !e_player zm_weapons::ammo_give( w_weapon ) )
	{
		e_player PlaySound( "zmb_no_cha_ching" );
		return false;
	}

	return zm_montecalo_util::try_buy( e_player, n_cost );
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
