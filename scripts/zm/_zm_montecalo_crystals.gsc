#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_powerups;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_fx;

#insert scripts\shared\shared.gsh;

#precache( "fx", "electric/fx_elec_sparks_burst_xlg_os" );
#precache( "fx", "dlc0/factory/fx_teleporter_elec_strike_sparks_os" );

#namespace zm_montecalo_crystals;

#define CRYSTAL_DEFAULT_HP        100
#define CRYSTAL_BASE_POINTS       500     // puntos para el jugador que la rompe
#define CRYSTAL_POINTS_PER_STEP   100     // extra por cada copa ya destruida
#define CRYSTAL_TEAM_POINTS       250     // puntos para cada jugador (premio de equipo)
#define CRYSTAL_ROLL_POINTS       40      // % puntos propios
#define CRYSTAL_ROLL_POWERUP      35      // % power-up (el resto: oleada de equipo)

//*****************************************************************************
// COPAS PISTON - trofeos destructibles (oro, plata y bronce)
//
// Sustituyen a los cristales de Eter Oscuro. El modulo, la flag
// "crystals_destroyed" y el targetname "aether_crystal" conservan el nombre
// antiguo para no romper el .map ni los demas scripts.
//
// Radiant: script_int = vida (def. 100), script_count = id 1..63 para el
// temblor en el cliente. El FX de rotura lo lanza este script: no hacen falta
// exploders en Radiant.
//*****************************************************************************

function init()
{
	if ( !level flag::exists( "crystals_destroyed" ) )
	{
		level flag::init( "crystals_destroyed" );
	}

	level._effect[ "mc_crystal_burst" ]  = "electric/fx_elec_sparks_burst_xlg_os";
	level._effect[ "mc_crystal_strike" ] = "dlc0/factory/fx_teleporter_elec_strike_sparks_os";

	level.montecalo_crystals_total = 0;
	level.montecalo_crystals_remaining = 0;
	level.montecalo_crystals_destroyed = 0;

	level thread watch_crystals();
}

function private watch_crystals()
{
	level flag::wait_till( "initial_blackscreen_passed" );

	a_crystals = GetEntArray( "aether_crystal", "targetname" );
	if ( !isdefined( a_crystals ) || a_crystals.size == 0 )
	{
		// Sin copas colocadas en Radiant (p.ej. blockout temprano) el paso
		// del Easter Egg quedaria bloqueado: lo marcamos como completado.
		level flag::set( "crystals_destroyed" );
		return;
	}

	level.montecalo_crystals_total = a_crystals.size;
	level.montecalo_crystals_remaining = a_crystals.size;

	n_auto_id = 0;
	foreach ( e_crystal in a_crystals )
	{
		n_auto_id++;
		e_crystal.montecalo_fx_id = n_auto_id;
		if ( isdefined( e_crystal.script_count ) && e_crystal.script_count > 0 )
		{
			e_crystal.montecalo_fx_id = e_crystal.script_count;
		}

		e_crystal thread crystal_think();
	}
}

function private crystal_think()
{
	self SetCanDamage( true );
	n_hp = CRYSTAL_DEFAULT_HP;
	if ( isdefined( self.script_int ) && self.script_int > 0 )
	{
		n_hp = self.script_int;
	}

	e_breaker = undefined;
	while ( n_hp > 0 )
	{
		self waittill( "damage", n_damage, e_attacker, v_dir, v_point, str_mod );

		if ( !isdefined( e_attacker ) || !IsPlayer( e_attacker ) )
		{
			continue;
		}

		e_breaker = e_attacker;
		n_hp -= n_damage;
	}

	v_origin = self.origin;
	n_fx_id = self.montecalo_fx_id;
	// El sonido va en la posicion y no en la entidad: si se reproduce en self,
	// el Delete() de la linea siguiente lo corta antes de oirse.
	PlaySoundAtPosition( "mc_crystal_break", v_origin );
	PlayFX( level._effect[ "mc_crystal_burst" ], v_origin + ( 0, 0, 20 ) );
	PlayFX( level._effect[ "mc_crystal_strike" ], v_origin );
	self Delete();

	// Contadores ANTES de las recompensas: GSC es cooperativo (un solo hilo a la
	// vez) pero asi dos copas rotas en el mismo frame no repiten progreso.
	level.montecalo_crystals_remaining--;
	level.montecalo_crystals_destroyed++;
	n_destroyed = level.montecalo_crystals_destroyed;
	b_last = ( level.montecalo_crystals_remaining <= 0 );

	level thread zm_montecalo_fx::crystal_break( n_fx_id );
	grant_crystal_reward( e_breaker, v_origin, n_destroyed, b_last );

	IPrintLnBold( "Copa Piston destruida (" + n_destroyed + "/" + level.montecalo_crystals_total + ")" );

	if ( b_last )
	{
		level flag::set( "crystals_destroyed" );
		IPrintLnBold( "Las " + level.montecalo_crystals_total + " Copas Piston destruidas!" );
	}
}

//*****************************************************************************
// RECOMPENSAS
//   40% puntos para quien la rompe (crecen con el progreso)
//   35% power-up (full_ammo / double_points / insta_kill / carpenter; nuke raro)
//   25% "premio de equipo": puntos para todo el equipo
//   Ultima copa: siempre suelta Max Ammo.
//*****************************************************************************

function private grant_crystal_reward( e_player, v_origin, n_destroyed, b_last )
{
	if ( b_last )
	{
		level thread zm_powerups::specific_powerup_drop( "full_ammo", v_origin );
		return;
	}

	n_roll = RandomInt( 100 );

	if ( n_roll < CRYSTAL_ROLL_POINTS )
	{
		if ( isdefined( e_player ) && zm_utility::is_player_valid( e_player ) )
		{
			n_points = CRYSTAL_BASE_POINTS + ( CRYSTAL_POINTS_PER_STEP * ( n_destroyed - 1 ) );
			e_player zm_score::add_to_player_score( n_points );
			IPrintLnBold( "+" + n_points + " puntos por la Copa Piston" );
		}
		return;
	}

	if ( n_roll < ( CRYSTAL_ROLL_POINTS + CRYSTAL_ROLL_POWERUP ) )
	{
		level thread zm_powerups::specific_powerup_drop( pick_powerup(), v_origin );
		return;
	}

	foreach ( e_other in GetPlayers() )
	{
		if ( zm_utility::is_player_valid( e_other ) )
		{
			e_other zm_score::add_to_player_score( CRYSTAL_TEAM_POINTS );
		}
	}
	IPrintLnBold( "Premio de equipo: +" + CRYSTAL_TEAM_POINTS + " puntos para todos" );
}

function private pick_powerup()
{
	// Pesos: full_ammo x3, double_points x3, insta_kill x2, carpenter x2, nuke x1
	a_bag = array( "full_ammo", "full_ammo", "full_ammo", "double_points", "double_points", "double_points", "insta_kill", "insta_kill", "carpenter", "carpenter", "nuke" );
	return array::random( a_bag );
}
