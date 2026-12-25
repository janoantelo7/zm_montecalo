#using scripts\shared\ai\zombie_utility;
#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_zonemgr;
#using scripts\zm\_zm_montecalo_bus;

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
#define CASTLE_SPAWN_CANDIDATES   5       // en el castillo, puntos mas cercanos entre los que se sortea
#define CASTLE_SPAWN_DIST_MIN     250     // y a mas de esto del jugador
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
// Circuito y castillo son dos sitios separados: en cada uno solo salen zombis y perros si
// hay alguien alli. Quien va de viaje en el autobus no esta en ninguno hasta que baja. Si en
// el lado de un zombi no queda nadie, vuelve a la cola y sale cerca de donde haya jugadores.
// Los perros que se quedan solos pasan directamente al otro lado.
//
// Nunca recicla: perros, el mini-jefe del kart (b_ignore_cleanup) ni zombis que aun
// salen del suelo.
//*****************************************************************************

function init()
{
	level.zm_custom_spawn_location_selection = &pick_spawn_location;
	level.dog_spawn_func = &pick_dog_location;
	level.custom_dog_target_validity_check = &check_dog_target;
	level thread cleanup_main();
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
			if ( isdefined( e_ai ) && e_ai can_be_recycled() )
			{
				if ( !zm_montecalo_bus::is_anyone_on_side( e_ai.origin ) || ( !b_grace && e_ai should_recycle( b_round_end ) ) )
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
		// Los que van de viaje en el autobus o estan en el otro lado no cuentan (_zm_montecalo_bus.gsc)
		if ( e_player zm_montecalo_bus::is_travelling() )
		{
			continue;
		}
		if ( zm_montecalo_bus::is_castle_side( e_player.origin ) != zm_montecalo_bus::is_castle_side( self.origin ) )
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

// Los puntos o jugadores de un solo lado: castillo o circuito
function private keep_side( a_things, b_castle )
{
	a_side = [];
	foreach ( thing in a_things )
	{
		if ( zm_montecalo_bus::is_castle_side( thing.origin ) == b_castle )
		{
			a_side[ a_side.size ] = thing;
		}
	}
	return a_side;
}

// En el castillo salen del suelo, en uno de los puntos mas cercanos al jugador pero no encima
function private pick_castle_spot( a_spots, a_players )
{
	e_player = array::random( a_players );
	a_candidates = [];
	foreach ( s_spot in ArraySortClosest( a_spots, e_player.origin ) )
	{
		if ( Distance( s_spot.origin, e_player.origin ) < CASTLE_SPAWN_DIST_MIN )
		{
			continue;
		}
		a_candidates[ a_candidates.size ] = s_spot;
		if ( a_candidates.size >= CASTLE_SPAWN_CANDIDATES )
		{
			break;
		}
	}

	if ( a_candidates.size > 0 )
	{
		return array::random( a_candidates );
	}
	return array::random( a_spots );
}

// Jugadores que deciden en que lado sale algo: a los que se puede perseguir o, si no hay
// ninguno (estan todos abatidos), los que esten en alguno de los dos sitios
function private get_spawn_players()
{
	a_players = zm_montecalo_bus::get_huntable();
	if ( a_players.size == 0 && level.montecalo_castle_open )
	{
		a_players = zm_montecalo_bus::get_present();
	}
	return a_players;
}

// Los puntos de un solo lado. Si no hay ninguno activo, los de la zona fija de ese lado: nunca los del otro
function private side_spots( a_spots, b_castle, str_type )
{
	a_side = [];
	if ( isdefined( a_spots ) )
	{
		a_side = keep_side( a_spots, b_castle );
	}
	if ( a_side.size > 0 )
	{
		return a_side;
	}

	str_zone = "start_zone";
	if ( b_castle )
	{
		str_zone = "castillo_zone";
	}
	foreach ( s_spot in level.zones[ str_zone ].a_loc_types[ str_type ] )
	{
		if ( !isdefined( s_spot.is_enabled ) || s_spot.is_enabled )
		{
			a_side[ a_side.size ] = s_spot;
		}
	}
	return a_side;
}

// Primero se elige el lado: el de un jugador al azar, asi se reparten segun cuantos haya en
// cada uno. Los zombis normales salen al azar entre las ventanas cercanas. Los reciclados, cerca de
// un jugador (por turnos) y a ser posible por delante de el.
function private pick_spawn_location( a_spots )
{
	a_players = get_spawn_players();
	b_castle = false;
	if ( a_players.size > 0 )
	{
		e_any = array::random( a_players );
		b_castle = zm_montecalo_bus::is_castle_side( e_any.origin );
		a_players = keep_side( a_players, b_castle );
	}

	a_side = side_spots( a_spots, b_castle, "zombie_location" );
	if ( b_castle )
	{
		return pick_castle_spot( a_side, a_players );
	}

	a_spots = near_spots( a_side, a_players );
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

// Como dog_spawn_factory_logic() de _zm_ai_dogs, pero solo en el lado de su objetivo
function private pick_dog_location( a_spawners, e_target )
{
	// _zm_ai_dogs puede elegir a uno que va de viaje: se cambia por alguien que este en un sitio
	if ( !isdefined( e_target ) || isdefined( e_target.montecalo_bus_seat ) )
	{
		a_players = get_spawn_players();
		if ( a_players.size == 0 )
		{
			return array::random( side_spots( level.zm_loc_types[ "dog_location" ], false, "dog_location" ) );
		}
		e_target = array::random( a_players );
	}

	a_side = side_spots( level.zm_loc_types[ "dog_location" ], zm_montecalo_bus::is_castle_side( e_target.origin ), "dog_location" );

	foreach ( s_loc in array::randomize( a_side ) )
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
	return array::random( a_side );
}

// self = perro. Lo llama _zm_ai_dogs cada 0,2 s. Si su objetivo va en el autobus o esta en el
// otro lado, busca a otro del suyo; si no queda nadie, el perro pasa al lado donde haya gente.
function private check_dog_target()
{
	b_castle = zm_montecalo_bus::is_castle_side( self.origin );
	e_target = self.favoriteenemy;
	if ( isdefined( e_target ) && !isdefined( e_target.montecalo_bus_seat ) && zm_montecalo_bus::is_castle_side( e_target.origin ) == b_castle )
	{
		return;
	}

	a_players = zm_montecalo_bus::get_huntable();
	if ( a_players.size == 0 )
	{
		return;
	}

	a_side = keep_side( a_players, b_castle );
	if ( a_side.size > 0 )
	{
		self.favoriteenemy = ArrayGetClosest( self.origin, a_side );
		return;
	}

	e_target = array::random( a_players );
	s_loc = pick_dog_location( undefined, e_target );
	if ( isdefined( s_loc ) && zm_montecalo_bus::is_castle_side( s_loc.origin ) != b_castle )
	{
		self.favoriteenemy = e_target;
		self ForceTeleport( s_loc.origin, self.angles );
	}
}
