#using scripts\codescripts\struct;

#using scripts\shared\array_shared;
#using scripts\shared\callbacks_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\laststand_shared;
#using scripts\shared\math_shared;
#using scripts\shared\util_shared;

#insert scripts\shared\shared.gsh;

#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_bus_path;
#using scripts\zm\_zm_montecalo_util;

#namespace zm_montecalo_bus;

#precache( "model", "mc_env_autobus" );

#define BUS_STEP            0.25    // segundos por muestra del recorrido (ruta.paso_s en autobus_config.json)
#define BUS_BOARD_TIME      15      // segundos en la parada desde que sube el primero
#define BUS_CASTLE_TIME     120     // segundos de visita al castillo
#define BUS_FULL_TIME       3       // segundos si ya han subido todos
#define BUS_FLOOR_Z         33      // altura del piso del autobus sobre el suelo
#define BUS_MAX_SEATS       4
#define BUS_CASTLE_X        -9000   // al oeste de esta X es el castillo; al este, el circuito

//*****************************************************************************
// BUS - Autobus de la parada del circuito al castillo de Vimianzo (primera version)
//
// 1. Con el porton de la valla sur abierto (zombie_door de 1500 puntos, en el .map)
//    se llega al anden. Pulsando usar junto a la puerta se sube.
// 2. A los 15 s de subir el primero (3 s si estan todos) el autobus sale. Antes de
//    salir se puede bajar manteniendo usar.
// 3. En el castillo bajan todos y hay 2 minutos. Avisa a los 60, 30 y 10 segundos.
//    Quien no haya subido al acabar vuelve tambien: nadie se queda alli.
// 4. De vuelta en la parada bajan todos y el autobus queda listo para otro viaje.
//
// Los que van sentados no son objetivo de los zombis. En el castillo si: al bajar, la
// ronda sigue alli (_zm_montecalo_cleanup.gsc reparte los zombis entre los dos sitios).
// Solo mientras TODOS los jugadores vivos van de viaje no salen zombis nuevos.
//
// Si el castillo no tiene NavMesh, los zombis no podrian andar: se queda sin ellos y la
// visita es un descanso, en vez de romper la ronda (ver open_castle_spots).
//*****************************************************************************

function init()
{
	level.montecalo_bus_state = "parada";
	level.montecalo_bus_paused_spawns = false;
	level.montecalo_castle_open = false;    // true = los zombis pueden andar por el castillo

	// Los viajeros nunca mueren por estar fuera de la zona jugable
	level.player_out_of_playable_area_monitor_callback = &out_of_area_can_kill;

	callback::on_spawned( &on_player_spawned );

	level thread bus_main();
	level thread watch_away_players();
}

// self = jugador. false = no matarlo
function private out_of_area_can_kill()
{
	return !IS_TRUE( self.montecalo_bus_away );
}

// Si murio en el viaje y reaparece en la ronda siguiente, ya no es viajero
function private on_player_spawned()
{
	self clear_rider();
}

//*****************************************************************************
// CICLO DEL AUTOBUS
//*****************************************************************************

function private bus_main()
{
	level endon( "end_game" );

	while ( !level flag::exists( "initial_blackscreen_passed" ) )
	{
		wait( 0.05 );
	}
	level flag::wait_till( "initial_blackscreen_passed" );
	open_castle_spots();

	a_out = zm_montecalo_bus_path::get_path_out();
	a_back = zm_montecalo_bus_path::get_path_back();

	e_bus = util::spawn_model( "mc_env_autobus", a_out[0][0], a_out[0][1] );
	e_bus SetMovingPlatformEnabled( true );
	level.montecalo_bus = e_bus;
	e_bus create_seats();

	t_circuit = zm_montecalo_util::spawn_use_trigger( zm_montecalo_bus_path::get_circuit_door(), 60, 72, "Pulsa ^3&&1^7 para subir al autobus al Castillo de Vimianzo" );
	t_castle = zm_montecalo_util::spawn_use_trigger( zm_montecalo_bus_path::get_castle_door(), 72, 72, "Pulsa ^3&&1^7 para subir al autobus de vuelta" );
	t_castle TriggerEnable( false );
	level thread board_trigger_think( t_circuit );
	level thread board_trigger_think( t_castle );

	while ( true )
	{
		level.montecalo_bus_state = "parada";
		t_circuit TriggerEnable( true );
		wait_for_passengers();
		t_circuit TriggerEnable( false );

		level.montecalo_bus_state = "viaje";
		foreach ( e_player in get_seated() )
		{
			e_player.montecalo_bus_away = true;
		}
		e_bus drive( a_out );

		unload( zm_montecalo_bus_path::get_castle_spots(), zm_montecalo_bus_path::get_castle_yaw(), false );
		level.montecalo_bus_state = "castillo";
		t_castle TriggerEnable( true );
		castle_visit();
		t_castle TriggerEnable( false );

		level.montecalo_bus_state = "viaje";
		board_everyone_left();
		e_bus drive( a_back );
		unload( zm_montecalo_bus_path::get_circuit_spots(), zm_montecalo_bus_path::get_circuit_yaw(), true );
	}
}

// Desactiva las salidas del castillo que no tengan NavMesh al lado
function private open_castle_spots()
{
	// Las semillas solo sirven al compilar el NavMesh: fuera, para que nunca salga nada de ellas
	foreach ( e_seed in GetEntArray( "castillo_navmesh_seed", "script_noteworthy" ) )
	{
		e_seed Delete();
	}

	n_bad = 0;
	foreach ( s_spot in struct::get_array( "castillo_zone_spawners", "targetname" ) )
	{
		if ( isdefined( GetClosestPointOnNavMesh( s_spot.origin, 64, 15 ) ) )
		{
			level.montecalo_castle_open = true;
		}
		else
		{
			s_spot.is_enabled = false;      // la respeta create_spawner_list() de _zm_zonemgr
			n_bad++;
		}
	}

	if ( n_bad > 0 || !level.montecalo_castle_open )
	{
		zm_montecalo_util::log( "[Autobus] ", "Salidas del castillo sin NavMesh: " + n_bad );
	}
}

// Espera pasajeros; vuelve cuando toca salir con al menos uno.
function private wait_for_passengers()
{
	n_left = BUS_BOARD_TIME;
	b_counting = false;
	while ( true )
	{
		wait( 0.25 );

		a_seated = get_seated();
		if ( a_seated.size == 0 )
		{
			n_left = BUS_BOARD_TIME;
			b_counting = false;
			continue;
		}

		if ( !b_counting )
		{
			b_counting = true;
			announce( GetPlayers(), "El autobus al castillo sale en " + BUS_BOARD_TIME + " segundos" );
		}
		if ( a_seated.size >= get_living().size && n_left > BUS_FULL_TIME )
		{
			n_left = BUS_FULL_TIME;
		}

		n_left -= 0.25;
		if ( n_left <= 0 )
		{
			return;
		}
	}
}

function private castle_visit()
{
	announce( get_away(), "Castillo de Vimianzo. El autobus vuelve en 2 minutos" );

	n_left = BUS_CASTLE_TIME;
	while ( n_left > 0 )
	{
		wait( 1 );
		n_left--;

		a_away = get_away();
		if ( a_away.size == 0 )
		{
			return;     // se han desconectado o han muerto: el autobus vuelve vacio
		}
		if ( get_seated().size >= a_away.size && n_left > BUS_FULL_TIME )
		{
			n_left = BUS_FULL_TIME;
		}
		if ( n_left == 60 || n_left == 30 || n_left == 10 )
		{
			announce( a_away, "El autobus sale en " + n_left + " segundos" );
			zm_montecalo_util::play_sound_safe( level.montecalo_bus, "mc_kart_boss_engine_start" );
		}
	}
}

// self = autobus. Recorre las muestras; la primera es donde ya esta parado.
function private drive( a_path )
{
	self PlaySound( "mc_kart_boss_engine_start" );
	self PlayLoopSound( "mc_kart_boss_engine_loop", 1 );
	wait( 1 );

	for ( i = 1; i < a_path.size; i++ )
	{
		// Giro relativo al angulo actual: nunca da la vuelta larga al pasar de 180 grados
		v_from = self.angles;
		v_to = a_path[i][1];
		v_turn = ( AngleClamp180( v_to[0] - v_from[0] ), AngleClamp180( v_to[1] - v_from[1] ), 0 );

		self MoveTo( a_path[i][0], BUS_STEP );
		self RotateTo( v_from + v_turn, BUS_STEP );
		wait( BUS_STEP );
	}

	self StopLoopSound( 1 );
	wait( 0.5 );
}

//*****************************************************************************
// SUBIR Y BAJAR
//*****************************************************************************

// self = autobus. Cuatro sitios en el pasillo, mirando al frente.
function private create_seats()
{
	level.montecalo_bus_seats = [];
	a_x = array( 96, 52, 8, -36 );
	a_y = array( -6, 6, -6, 6 );
	for ( i = 0; i < BUS_MAX_SEATS; i++ )
	{
		v_offset = ( a_x[i], a_y[i], BUS_FLOOR_Z );
		e_seat = util::spawn_model( "tag_origin", self LocalToWorldCoords( v_offset ), self.angles );
		e_seat LinkTo( self, "tag_origin", v_offset, ( 0, 0, 0 ) );
		level.montecalo_bus_seats[i] = e_seat;
	}
}

function private board_trigger_think( e_trig )
{
	level endon( "end_game" );

	while ( true )
	{
		e_trig waittill( "trigger", e_player );
		if ( !isdefined( e_player ) || !zm_utility::is_player_valid( e_player ) || isdefined( e_player.montecalo_bus_seat ) )
		{
			continue;
		}
		e_player board();
	}
}

function private get_free_seat()
{
	foreach ( e_seat in level.montecalo_bus_seats )
	{
		b_free = true;
		foreach ( e_player in GetPlayers() )
		{
			if ( isdefined( e_player.montecalo_bus_seat ) && e_player.montecalo_bus_seat == e_seat )
			{
				b_free = false;
				break;
			}
		}
		if ( b_free )
		{
			return e_seat;
		}
	}
	return undefined;
}

// self = jugador
function private board()
{
	e_seat = get_free_seat();
	if ( !isdefined( e_seat ) )
	{
		return false;
	}

	self.montecalo_bus_seat = e_seat;
	self set_ignored( true );

	self SetOrigin( e_seat.origin );
	self SetPlayerAngles( ( 0, e_seat.angles[1], 0 ) );
	// Sujeto al asiento, con la vista libre: se puede mirar y disparar por las ventanas
	self PlayerLinkToDelta( e_seat, "tag_origin", 1, 180, 180, 75, 75, true );
	if ( level.montecalo_bus_state == "parada" )
	{
		self IPrintLnBold( "Manten [{+activate}] para bajar" );
		self thread leave_before_departure();
	}
	return true;
}

// self = jugador. Mientras el autobus espera en la parada, mantener usar medio segundo = bajar.
// (mantener y no pulsar: en mando es el mismo boton que recargar)
function private leave_before_departure()
{
	self notify( "montecalo_bus_leave_watch" );
	self endon( "montecalo_bus_leave_watch" );
	self endon( "disconnect" );
	level endon( "end_game" );

	while ( self UseButtonPressed() )
	{
		wait( 0.05 );
	}
	n_held = 0;
	while ( isdefined( self.montecalo_bus_seat ) && level.montecalo_bus_state == "parada" )
	{
		if ( self UseButtonPressed() )
		{
			n_held += 0.05;
		}
		else
		{
			n_held = 0;
		}
		if ( n_held >= 0.5 )
		{
			a_spots = zm_montecalo_bus_path::get_circuit_spots();
			self put_down( a_spots[ self GetEntityNumber() % a_spots.size ], zm_montecalo_bus_path::get_circuit_yaw() );
			self clear_rider();
			return;
		}
		wait( 0.05 );
	}
}

// self = jugador
function private put_down( v_spot, n_yaw )
{
	self Unlink();
	self.montecalo_bus_seat = undefined;
	self SetOrigin( v_spot );
	self SetPlayerAngles( ( 0, n_yaw, 0 ) );
}

// Baja a todos los que van sentados. b_home: ya estan en el circuito, dejan de ser viajeros.
function private unload( a_spots, n_yaw, b_home )
{
	n_spot = 0;
	foreach ( e_player in get_seated() )
	{
		e_player put_down( a_spots[ n_spot % a_spots.size ], n_yaw );
		n_spot++;
		if ( b_home )
		{
			e_player clear_rider();
		}
		else if ( level.montecalo_castle_open )
		{
			e_player set_ignored( false );      // en el castillo tambien los persiguen
		}
	}

	if ( b_home )
	{
		// Red de seguridad: si alguien siguiera fuera sin ir sentado, vuelve igual
		foreach ( e_player in get_away() )
		{
			e_player put_down( a_spots[ n_spot % a_spots.size ], n_yaw );
			n_spot++;
			e_player clear_rider();
		}
	}
}

// Fin de la visita: sube a los que falten, esten donde esten y aunque esten abatidos.
function private board_everyone_left()
{
	foreach ( e_player in get_away() )
	{
		if ( !isdefined( e_player.montecalo_bus_seat ) )
		{
			e_player board();
			e_player IPrintLnBold( "El autobus no espera: vuelves al circuito" );
		}
	}
}

// self = jugador. Los zombis no van a por quien va sentado en el autobus.
function private set_ignored( b_ignored )
{
	if ( b_ignored && !IS_TRUE( self.montecalo_bus_ignored ) )
	{
		self.montecalo_bus_ignored = true;
		self zm_utility::increment_ignoreme();
	}
	else if ( !b_ignored && IS_TRUE( self.montecalo_bus_ignored ) )
	{
		self.montecalo_bus_ignored = undefined;
		self zm_utility::decrement_ignoreme();
	}
}

// self = jugador. Deja de ser viajero; se puede llamar mas de una vez.
function private clear_rider()
{
	if ( isdefined( self.montecalo_bus_seat ) )
	{
		self Unlink();
		self.montecalo_bus_seat = undefined;
	}
	self.montecalo_bus_away = undefined;
	self set_ignored( false );
}

//*****************************************************************************
// JUGADORES
//*****************************************************************************

// Vivos o abatidos, pero no espectadores
function private get_living()
{
	a_living = [];
	foreach ( e_player in GetPlayers() )
	{
		if ( isdefined( e_player ) && e_player.sessionstate == "playing" )
		{
			a_living[ a_living.size ] = e_player;
		}
	}
	return a_living;
}

function private get_seated()
{
	a_seated = [];
	foreach ( e_player in get_living() )
	{
		if ( isdefined( e_player.montecalo_bus_seat ) )
		{
			a_seated[ a_seated.size ] = e_player;
		}
	}
	return a_seated;
}

function private get_away()
{
	a_away = [];
	foreach ( e_player in get_living() )
	{
		if ( IS_TRUE( e_player.montecalo_bus_away ) )
		{
			a_away[ a_away.size ] = e_player;
		}
	}
	return a_away;
}

// true = lado del castillo; false = lado del circuito
function is_castle_side( v_pos )
{
	return ( v_pos[0] < BUS_CASTLE_X );
}

// self = jugador. Va sentado en el autobus durante un viaje: no esta en ningun lado hasta que baja.
// (Sentado en la parada antes de salir sigue contando como en el circuito)
function is_travelling()
{
	return ( isdefined( self.montecalo_bus_seat ) && IS_TRUE( self.montecalo_bus_away ) );
}

// Jugadores vivos o abatidos que estan en el circuito o en el castillo, sin los que van de viaje
function get_present()
{
	a_present = [];
	foreach ( e_player in get_living() )
	{
		if ( !( e_player is_travelling() ) )
		{
			a_present[ a_present.size ] = e_player;
		}
	}
	return a_present;
}

// Hay algun jugador vivo o abatido en el mismo lado que v_pos. Los que van de viaje no cuentan.
function is_anyone_on_side( v_pos )
{
	b_castle = is_castle_side( v_pos );
	foreach ( e_player in get_present() )
	{
		if ( is_castle_side( e_player.origin ) == b_castle )
		{
			return true;
		}
	}
	return false;
}

// Jugadores a por los que pueden ir los zombis: en pie y sin ir sentados en el autobus
function get_huntable()
{
	a_huntable = [];
	foreach ( e_player in get_living() )
	{
		if ( isdefined( e_player.montecalo_bus_seat ) || !zm_utility::is_player_valid( e_player ) )
		{
			continue;
		}
		if ( IS_TRUE( e_player.montecalo_bus_away ) && !level.montecalo_castle_open )
		{
			continue;
		}
		a_huntable[ a_huntable.size ] = e_player;
	}
	return a_huntable;
}

function private announce( a_players, str_text )
{
	foreach ( e_player in a_players )
	{
		e_player IPrintLnBold( str_text );
	}
}

// Con todos de viaje no salen zombis: la ronda espera a que baje alguno.
// Tambien suelta a los que han muerto durante el viaje.
function private watch_away_players()
{
	level endon( "end_game" );

	while ( true )
	{
		wait( 0.5 );

		foreach ( e_player in GetPlayers() )
		{
			if ( e_player.sessionstate != "playing" && ( isdefined( e_player.montecalo_bus_seat ) || IS_TRUE( e_player.montecalo_bus_away ) ) )
			{
				e_player clear_rider();
			}
		}

		if ( !level flag::exists( "spawn_zombies" ) )
		{
			continue;
		}

		n_living = get_living().size;
		b_all_away = ( n_living > 0 && get_away().size >= n_living && get_huntable().size == 0 );
		if ( b_all_away && !level.montecalo_bus_paused_spawns && level flag::get( "spawn_zombies" ) )
		{
			level.montecalo_bus_paused_spawns = true;
			level flag::clear( "spawn_zombies" );
		}
		else if ( !b_all_away && level.montecalo_bus_paused_spawns )
		{
			level.montecalo_bus_paused_spawns = false;
			level flag::set( "spawn_zombies" );
		}
	}
}
