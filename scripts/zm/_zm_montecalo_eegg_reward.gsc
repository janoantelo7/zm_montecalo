#using scripts\codescripts\struct;
#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_perks;
#using scripts\zm\_zm_powerups;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_utility;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_eegg_reward;

#define EEGG_REWARD_POINTS        5000
#define EEGG_REWARD_DROP_POWERUP  "free_perk"    // alternativa: "full_ammo"
#define EEGG_REWARD_DROP_FALLBACK "full_ammo"    // si el anterior no esta registrado
#define EEGG_REWARD_DROP_STRUCT   "eegg_reward_drop"
#define EEGG_REWARD_LOG_PREFIX    "[EEGG Reward] "

//*****************************************************************************
// EASTER EGG - Recompensa al completarlo
//
// Se engancha a _zm_montecalo_eegg.gsc mediante
// level.montecalo_eegg_reward_func. A cada jugador valido:
//   - EEGG_REWARD_POINTS puntos.
//   - Municion al maximo en sus armas actuales.
//   - Perkaholic: todas las perks registradas (level._custom_perks) que aun
//     no tenga.
// Ademas, si existe el script_struct "eegg_reward_drop", suelta alli un
// power-up (EEGG_REWARD_DROP_POWERUP). Si no existe, solo se hace log.
//
// Uso: zm_montecalo_eegg_reward::init() DESPUES de zm_usermap::main() y
// manage_zones(), y ANTES de zm_montecalo_eegg::init().
//*****************************************************************************

function init()
{
	level.montecalo_eegg_reward_func = &grant_reward;
}

function grant_reward()
{
	log( "Entregando recompensa del Easter Egg" );
	IPrintLnBold( "Recompensa del Eter: +" + EEGG_REWARD_POINTS + " puntos, municion maxima y todas las perks!" );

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

	self zm_score::add_to_player_score( EEGG_REWARD_POINTS );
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
