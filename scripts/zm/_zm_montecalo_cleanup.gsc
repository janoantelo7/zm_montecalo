#using scripts\shared\ai\zombie_utility;
#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_zonemgr;
#using scripts\zm\_zm_montecalo_castillo;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_cleanup;

// Distancias en unidades de Radiant (39,37 u = 1 m)
#define CLEANUP_INTERVAL          3       // segundos entre repasos
#define CLEANUP_ROUND_GRACE       20      // segundos desde el inicio de ronda sin limpiar (30 hasta la ronda 5)
#define CLEANUP_ROUND_GRACE_EARLY 30
#define CLEANUP_AGE_MIN           5000    // ms de vida minimos (zona inactiva)
#define CLEANUP_AGE_MIN_ACTIVE    20000   // ms de vida minimos (zona activa)
#define CLEANUP_AGE_TIMEOUT       45000   // ms: se limpia aunque siga atascado en su ventana
#define CLEANUP_DIST_INACTIVE     800     // zona sin jugadores cerca
#define CLEANUP_DIST_ACTIVE       2600    // zona activa: pista abierta, solo los muy rezagados
#define CLEANUP_DIST_ROUND_END    3200    // con menos de 3 zombis vivos y ninguno por salir
#define CLEANUP_FOV_COS           0.766   // cos(40): 80 grados de vision
#define RESPAWN_CANDIDATES        3       // puntos cercanos entre los que se sortea (cada zona tiene 3-4 ventanas)
#define SPAWN_DIST_MAX            2200    // un zombi nuevo sale en una ventana a menos de esto de algun jugador
#define SPAWN_MIN_SPOTS           3       // si hay menos ventanas cerca, se usan todas las activas
#define DOG_DIST_MIN              400     // perros: las distancias de _zm_ai_dogs
#define DOG_DIST_MAX              1000

//*****************************************************************************
// CLEANUP - Recicla los zombis rezagados (equivalente a zm_giant_cleanup_mgr)
//
// Cada CLEANUP_INTERVAL s mira los zombis vivos. A los que estan lejos de todos
// los jugadores y fuera de su vista los devuelve a la cola de la ronda: no dan
// puntos, no se pierden bajas y conservan la vida que les quedaba. Reaparecen en
// uno de los puntos mas cercanos por delante de un jugador.
//
// The Giant solo limpia zonas inactivas. En Montecalo las zonas son enormes y las
// vecinas cuentan como activas, asi que tambien se limpian zonas activas, pero
// con mucha mas distancia y edad minima.
//
// En el castillo no hay zombis ni perros: siempre salen en el circuito. Los que perseguian a
// alguien que se teletransporta se quedan donde estan y siguen contando para la ronda. Con
// todos en el castillo no se recicla a nadie: esperan a que vuelvan.
//
// Nunca recicla: perros, el mini-jefe del kart (b_ignore_cleanup) ni zombis que aun
// salen del suelo.
//*****************************************************************************

function init()
{
	level.zm_custom_spawn_location_selection = &pick_spawn_location;
	level.dog_spawn_func = &pick_dog_location;
	level.custom_dog_target_validity_check = &check_dog_target;
	level.gib_on_damage = &on_zombie_gibbed;
	level thread cleanup_main();
}

// Los Terrain Patches curvos de 01_Suelo_Jugable hacen que setPitchOrient()
// incline y levante el torso de los crawlers en el aire. Al limpiar el pitch
// quedan pegados al suelo sobre las pendientes suaves del circuito.
function private on_zombie_gibbed()
{
	if ( !isdefined( self ) || !IsAlive( self ) )
	{
		return;
	}

	if ( IS_TRUE( self.missingLegs ) && !IS_TRUE( self.montecalo_crawler_flat ) )
	{
		self flatten_crawler();
	}
}

function private flatten_crawler()
{
	self.montecalo_crawler_flat = true;
	self ClearPitchOrient();
	self AllowPitchAngle( 0 );
}

function private cleanup_main()
{
	level endon( "end_game" );

	while ( !level flag::exists( "initial_blackscreen_passed" ) )
	{
		wait( 0.05 );
	}
	level flag::wait_till( "initial_blackscreen_passed" );

	while ( true )
	{
		wait( CLEANUP_INTERVAL );

		if ( !isdefined( level.round_start_time ) || !isdefined( level.round_number ) )
		{
			continue;
		}

		n_grace = CLEANUP_ROUND_GRACE;
		if ( level.round_number <= 5 )
		{
			n_grace = CLEANUP_ROUND_GRACE_EARLY;
		}
		b_grace = ( GetTime() - level.round_start_time < n_grace * 1000 );

		// Los ultimos zombis de la ronda: mas distancia, para que no aparezcan y
		// desaparezcan sin parar mientras alguien los busca
		b_round_end = ( level.zombie_total == 0 && zombie_utility::get_current_zombie_count() < 3 );

		foreach ( e_ai in GetAITeamArray( "axis" ) )
		{
			if ( isdefined( e_ai ) && IsAlive( e_ai ) && IS_TRUE( e_ai.missingLegs ) && !IS_TRUE( e_ai.montecalo_crawler_flat ) )
			{
				e_ai flatten_crawler();
			}
			if ( isdefined( e_ai ) && e_ai can_be_recycled() )
			{
				if ( !b_grace && e_ai should_recycle( b_round_end ) )
				{
					e_ai thread recycle();
				}
			}
			util::wait_network_frame();
		}
	}
}

// self = IA cualquiera
function private can_be_recycled()
{
	if ( !IsAlive( self ) || IS_TRUE( self.b_ignore_cleanup ) || IS_TRUE( self.in_the_ground ) )
	{
		return false;
	}
	return ( isdefined( self.archetype ) && self.archetype == "zombie" && isdefined( self.spawn_time ) );
}

// self = zombi
function private should_recycle( b_round_end )
{
	n_age = GetTime() - self.spawn_time;
	if ( n_age < CLEANUP_AGE_MIN )
	{
		return false;
	}

	// Aun esta rompiendo una ventana o entrando: dejarle terminar
	b_find_flesh = ( isdefined( self.script_string ) && self.script_string == "find_flesh" );
	if ( n_age < CLEANUP_AGE_TIMEOUT && !b_find_flesh && !IS_TRUE( self.completed_emerging_into_playable_area ) )
	{
		return false;
	}

	n_dist = CLEANUP_DIST_INACTIVE;
	if ( self zm_zonemgr::entity_in_active_zone() )
	{
		if ( n_age < CLEANUP_AGE_MIN_ACTIVE )
		{
			return false;
		}
		n_dist = CLEANUP_DIST_ACTIVE;
	}
	if ( b_round_end )
	{
		n_dist = CLEANUP_DIST_ROUND_END;
	}

	n_dist_sq = n_dist * n_dist;
	b_any_player = false;
	foreach ( e_player in GetPlayers() )
	{
		if ( !isdefined( e_player ) || e_player.sessionstate == "spectator" )
		{
			continue;
		}
		// Los que estan mejorando armas en el castillo no cuentan
		if ( zm_montecalo_castillo::is_castle_side( e_player.origin ) )
		{
			continue;
		}
		b_any_player = true;

		if ( DistanceSquared( self.origin, e_player.origin ) < n_dist_sq || self is_in_view_of( e_player ) )
		{
			return false;
		}
	}

	return b_any_player;
}

function private is_in_view_of( e_player )
{
	v_forward = AnglesToForward( e_player GetPlayerAngles() );
	v_to_me = VectorNormalize( self.origin - e_player.origin );
	return ( VectorDot( v_forward, v_to_me ) >= CLEANUP_FOV_COS );
}

// self = zombi. Lo devuelve a la cola de la ronda y lo borra.
function private recycle()
{
	if ( !IS_TRUE( self.exclude_cleanup_adding_to_total ) )
	{
		level.zombie_total++;
		level.zombie_respawns++;

		if ( self.health < self.maxhealth )
		{
			if ( !isdefined( level.a_zombie_respawn_health[ self.archetype ] ) )
			{
				level.a_zombie_respawn_health[ self.archetype ] = [];
			}
			n_next = level.a_zombie_respawn_health[ self.archetype ].size;
			level.a_zombie_respawn_health[ self.archetype ][ n_next ] = self.health;
		}
	}

	self zombie_utility::reset_attack_spot();
	self Kill();
	wait( 0.05 );
	if ( isdefined( self ) )
	{
		self Delete();
	}
}

// Dentro del circuito los zombis solo entran por las ventanas de la valla, y las zonas
// vecinas estan a mas de 3000 u.: se descartan las ventanas lejanas para que no se pasen
// la ronda andando.
function private near_spots( a_spots, a_players )
{
	a_near = [];
	foreach ( s_spot in a_spots )
	{
		foreach ( e_player in a_players )
		{
			if ( e_player.sessionstate != "spectator" && Distance2DSquared( s_spot.origin, e_player.origin ) < SPAWN_DIST_MAX * SPAWN_DIST_MAX )
			{
				a_near[ a_near.size ] = s_spot;
				break;
			}
		}
	}

	if ( a_near.size >= SPAWN_MIN_SPOTS )
	{
		return a_near;
	}
	return a_spots;
}

// Los zombis normales salen al azar entre las ventanas cercanas a los jugadores del circuito. Los
// reciclados, cerca de uno (por turnos) y a ser posible por delante de el.
function private pick_spawn_location( a_spots )
{
	a_players = zm_montecalo_castillo::get_circuit_players();
	a_spots = near_spots( a_spots, a_players );
	if ( !isdefined( level.zombie_respawns ) || level.zombie_respawns <= 0 || a_players.size == 0 )
	{
		return array::random( a_spots );
	}

	if ( !isdefined( level.montecalo_respawn_player_index ) )
	{
		level.montecalo_respawn_player_index = 0;
	}
	level.montecalo_respawn_player_index++;
	if ( level.montecalo_respawn_player_index >= a_players.size )
	{
		level.montecalo_respawn_player_index = 0;
	}
	e_player = a_players[ level.montecalo_respawn_player_index ];

	a_sorted = ArraySortClosest( a_spots, e_player.origin );
	v_forward = AnglesToForward( e_player GetPlayerAngles() );

	a_candidates = [];
	foreach ( s_spot in a_sorted )
	{
		if ( VectorDot( v_forward, s_spot.origin - e_player.origin ) >= 0 )
		{
			a_candidates[ a_candidates.size ] = s_spot;
			if ( a_candidates.size >= RESPAWN_CANDIDATES )
			{
				break;
			}
		}
	}

	if ( a_candidates.size > 0 )
	{
		return array::random( a_candidates );
	}
	return array::random( a_spots );
}

//*****************************************************************************
// PERROS
//*****************************************************************************

// Como dog_spawn_factory_logic() de _zm_ai_dogs, pero nunca hacia quien esta en el castillo
function private pick_dog_location( a_spawners, e_target )
{
	a_locs = level.zm_loc_types[ "dog_location" ];

	if ( !isdefined( e_target ) || zm_montecalo_castillo::is_castle_side( e_target.origin ) )
	{
		a_players = zm_montecalo_castillo::get_circuit_players();
		if ( a_players.size == 0 )
		{
			return array::random( a_locs );
		}
		e_target = array::random( a_players );
	}

	foreach ( s_loc in array::randomize( a_locs ) )
	{
		if ( isdefined( level.old_dog_spawn ) && level.old_dog_spawn == s_loc )
		{
			continue;
		}

		n_dist = Distance( s_loc.origin, e_target.origin );
		if ( n_dist > DOG_DIST_MIN && n_dist < DOG_DIST_MAX )
		{
			level.old_dog_spawn = s_loc;
			return s_loc;
		}
	}
	return array::random( a_locs );
}

// self = perro. Lo llama _zm_ai_dogs cada 0,2 s. Si su objetivo se va al castillo, busca a otro
// del circuito; si no queda nadie, espera a que vuelvan.
function private check_dog_target()
{
	if ( isdefined( self.favoriteenemy ) && !zm_montecalo_castillo::is_castle_side( self.favoriteenemy.origin ) )
	{
		return;
	}

	a_players = zm_montecalo_castillo::get_circuit_players();
	if ( a_players.size > 0 )
	{
		self.favoriteenemy = ArrayGetClosest( self.origin, a_players );
	}
}
