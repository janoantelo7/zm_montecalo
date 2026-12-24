#using scripts\codescripts\struct;
#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_magicbox;
#using scripts\zm\_zm_perks;
#using scripts\zm\_zm_powerups;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_weapons;
#using scripts\zm\_zm_montecalo_eegg;
#using scripts\zm\_zm_montecalo_util;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_eegg_reward;

#define EEGG_REWARD_DROP_POWERUP  "free_perk"    // alternativa: "full_ammo"
#define EEGG_REWARD_DROP_FALLBACK "full_ammo"    // si el anterior no esta registrado
#define EEGG_REWARD_DROP_STRUCT   "eegg_reward_drop"
#define EEGG_REWARD_LOG_PREFIX    "[EEGG Reward] "

// Compra de la Thundergun en la pared de los aseos
#define EEGG_GUN_WEAPON           "thundergun"
#define EEGG_GUN_WEAPON_UPGRADED  "thundergun_upgraded"
#define EEGG_GUN_COST             5000
#define EEGG_GUN_AMMO_COST        2500
#define EEGG_GUN_AMMO_COST_PAP    4500
#define EEGG_GUN_STRUCT           "eegg_gp_thundergun"  // script_struct: sitio del arma
#define EEGG_GUN_REACH            40    // El trigger queda delante de la pared
#define EEGG_GUN_TRIGGER_RADIUS   40
#define EEGG_GUN_TRIGGER_HEIGHT   72
#define EEGG_TUBE_STRUCT          "eegg_gp_tube"        // script_struct: fluorescente
#define EEGG_SND_TUBE             "mc_eegg_tube"

//*****************************************************************************
// EASTER EGG - Recompensa al completarlo
//
// Se engancha a _zm_montecalo_eegg.gsc mediante level.montecalo_eegg_reward_func:
//   - Perkaholic gratis a cada jugador vivo (level._custom_perks) y municion al
//     maximo. No da puntos.
//   - Chispea el fluorescente de los aseos del Bar y la silueta de tiza de la
//     pared se convierte en compra de la Thundergun (EEGG_GUN_COST).
//   - Opcional: power-up en el script_struct "eegg_reward_drop" si existe.
//
// La Thundergun solo se consigue aqui: remove_gun_from_box() la quita de la caja.
//
// Uso: zm_montecalo_eegg_reward::init() DESPUES de zm_usermap::main() y
// manage_zones(), y ANTES de zm_montecalo_eegg::init().
//*****************************************************************************

function init()
{
	level.montecalo_eegg_reward_func = &grant_reward;
}

// Llamar despues de cargar la tabla de armas. Para dejarla tambien en la caja
// basta con quitar la llamada en zm_montecalo.gsc (custom_add_weapons).
function remove_gun_from_box()
{
	w_gun = GetWeapon( EEGG_GUN_WEAPON );
	if ( isdefined( level.zombie_weapons ) && isdefined( level.zombie_weapons[ w_gun ] ) )
	{
		level.zombie_weapons[ w_gun ].is_in_box = false;
	}
}

function grant_reward()
{
	level endon( "end_game" );

	log( "Entregando recompensa del Easter Egg" );

	foreach ( e_player in GetPlayers() )
	{
		if ( !zm_utility::is_player_valid( e_player ) )
		{
			log( "Jugador no valido (caido o espectador): sin recompensa" );
			continue;
		}

		e_player thread reward_player();
	}

	drop_reward_powerup();
	unlock_gun_wall();
}

function private log( str_msg )
{
/#
	PrintLn( EEGG_REWARD_LOG_PREFIX + str_msg );
#/
}

//*****************************************************************************
// RECOMPENSA POR JUGADOR
//*****************************************************************************

function private reward_player()
{
	self endon( "disconnect" );

	self give_max_ammo();
	self give_all_perks();
}

function private give_max_ammo()
{
	a_weapons = self GetWeaponsListPrimaries();
	if ( !isdefined( a_weapons ) )
	{
		return;
	}

	foreach ( w_weapon in a_weapons )
	{
		self GiveMaxAmmo( w_weapon );
	}
}

// Perkaholic seguro: si no hay perks registradas, o el jugador cae a mitad,
// simplemente se deja de dar perks.
function private give_all_perks()
{
	if ( !isdefined( level._custom_perks ) )
	{
		log( "level._custom_perks no existe: sin Perkaholic" );
		return;
	}

	a_perks = GetArrayKeys( level._custom_perks );
	n_given = 0;

	foreach ( str_perk in a_perks )
	{
		if ( !zm_utility::is_player_valid( self ) )
		{
			log( self.playername + " ya no es valido: Perkaholic interrumpido" );
			break;
		}

		if ( !isdefined( str_perk ) )
		{
			continue;
		}

		if ( self HasPerk( str_perk ) )
		{
			continue;
		}

		self zm_perks::give_perk( str_perk, false );
		n_given++;

		// Escalonado para no saturar el frame (sonidos/animaciones de perk).
		wait( 0.25 );
	}

	log( self.playername + ": " + n_given + " perks entregadas" );
}

//*****************************************************************************
// POWER-UP EN RADIANT (opcional)
//*****************************************************************************

function private drop_reward_powerup()
{
	s_drop = struct::get( EEGG_REWARD_DROP_STRUCT, "targetname" );
	if ( !isdefined( s_drop ) )
	{
		log( "No hay script_struct '" + EEGG_REWARD_DROP_STRUCT + "': sin power-up" );
		return;
	}

	str_powerup = pick_registered_powerup();
	if ( !isdefined( str_powerup ) )
	{
		log( "Ni '" + EEGG_REWARD_DROP_POWERUP + "' ni '" + EEGG_REWARD_DROP_FALLBACK + "' estan registrados: sin power-up" );
		return;
	}

	log( "Soltando power-up '" + str_powerup + "' en " + s_drop.origin );
	level thread zm_powerups::specific_powerup_drop( str_powerup, s_drop.origin );
}

function private pick_registered_powerup()
{
	if ( !isdefined( level.zombie_powerups ) )
	{
		return undefined;
	}

	if ( isdefined( level.zombie_powerups[ EEGG_REWARD_DROP_POWERUP ] ) )
	{
		return EEGG_REWARD_DROP_POWERUP;
	}

	if ( isdefined( level.zombie_powerups[ EEGG_REWARD_DROP_FALLBACK ] ) )
	{
		return EEGG_REWARD_DROP_FALLBACK;
	}

	return undefined;
}

//*****************************************************************************
// THUNDERGUN EN LOS ASEOS DEL BAR
// La silueta de tiza es un misc_model visible desde la ronda 1. El arma y el
// trigger de compra se crean aqui, asi que antes no hay nada que comprar.
//*****************************************************************************

function private unlock_gun_wall()
{
	s_gun = struct::get( EEGG_GUN_STRUCT, "targetname" );
	if ( !isdefined( s_gun ) )
	{
		log( "No hay script_struct '" + EEGG_GUN_STRUCT + "': sin Thundergun en la pared" );
		return;
	}

	wait( 3 );
	spark_tube();

	w_gun = GetWeapon( EEGG_GUN_WEAPON );
	e_gun = zm_utility::spawn_weapon_model( w_gun, undefined, s_gun.origin, s_gun.angles, undefined );
	zm_montecalo_eegg::play_sparks( s_gun.origin );

	// El arma va paralela a la pared: su izquierda mira hacia dentro de los aseos
	v_center = s_gun.origin - ( AnglesToRight( s_gun.angles ) * EEGG_GUN_REACH );
	v_center = v_center - ( 0, 0, EEGG_GUN_TRIGGER_HEIGHT * 0.5 );
	e_trig = zm_montecalo_util::spawn_use_trigger( v_center, EEGG_GUN_TRIGGER_RADIUS, EEGG_GUN_TRIGGER_HEIGHT,
		"Pulsa ^3&&1^7 para Thundergun [Coste: " + EEGG_GUN_COST + "]  Municion [" + EEGG_GUN_AMMO_COST + "]  Mejorada [" + EEGG_GUN_AMMO_COST_PAP + "]" );
	e_trig thread gun_wall_think( w_gun );

	IPrintLnBold( "Algo chisporrotea en los aseos del Bar..." );
}

// El fluorescente falla varias veces antes de que aparezca el arma
function private spark_tube()
{
	s_tube = struct::get( EEGG_TUBE_STRUCT, "targetname" );
	if ( !isdefined( s_tube ) )
	{
		return;
	}

	PlaySoundAtPosition( EEGG_SND_TUBE, s_tube.origin );
	for ( i = 0; i < 4; i++ )
	{
		zm_montecalo_eegg::play_sparks( s_tube.origin );
		wait( RandomFloatRange( 0.25, 0.6 ) );
	}
}

// self = trigger de compra
function private gun_wall_think( w_gun )
{
	level endon( "end_game" );

	w_gun_upgraded = GetWeapon( EEGG_GUN_WEAPON_UPGRADED );

	while ( true )
	{
		self waittill( "trigger", e_player );

		if ( !zm_utility::is_player_valid( e_player ) || !e_player zm_magicbox::can_buy_weapon() )
		{
			continue;
		}

		if ( e_player HasWeapon( w_gun_upgraded ) )
		{
			buy_gun_ammo( e_player, w_gun_upgraded, EEGG_GUN_AMMO_COST_PAP );
		}
		else if ( e_player HasWeapon( w_gun ) )
		{
			buy_gun_ammo( e_player, w_gun, EEGG_GUN_AMMO_COST );
		}
		else if ( zm_montecalo_util::try_buy( e_player, EEGG_GUN_COST ) )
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
