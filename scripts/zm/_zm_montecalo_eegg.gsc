#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\laststand_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_ending;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_eegg;

#define EEGG_BEACON_TARGETNAME   "eegg_beacon"
#define EEGG_BEACON_COUNT        3
#define EEGG_LOG_PREFIX          "[EEGG] "

//*****************************************************************************
// EASTER EGG - Sistema de pasos reutilizable
//
// Cada paso es una funcion con nombre, su propio flag de nivel
// ("eegg_step_<N>_done", N empieza en 1) y un mensaje de log. Los pasos se
// ejecutan en orden: cada uno espera a que termine el anterior.
//
// Contrato de una funcion de paso:
//   - Se llama sobre "level" y BLOQUEA hasta que el paso se cumple.
//   - Devuelve true si el paso se ha completado.
//   - Devuelve false si falta algo de Radiant: el Easter Egg se detiene
//     (log en consola) pero el mapa sigue funcionando con normalidad.
//
// Pasos actuales:
//   1. Destruir todos los cristales de Eter Oscuro (flag "crystals_destroyed").
//   2. Activar la electricidad (flag "power_on").
//   3. Activar las 3 balizas (trigger_use "eegg_beacon", script_int 1..3, en orden).
//   4. Sobrevivir 1 ronda completa con alguien junto al helicoptero
//      (misma area que la extraccion de _zm_montecalo_ending.gsc).
//
// Al terminar: flag "eegg_complete" + level notify "montecalo_eegg_complete".
// Gancho opcional: level.montecalo_eegg_reward_func = &mi_modulo::recompensa;
//
// Uso: zm_montecalo_eegg::init() DESPUES de zm_usermap::main() y manage_zones().
//*****************************************************************************

function init()
{
	level.montecalo_eegg_steps = [];

	register_step( "destruir_cristales", &step_destroy_crystals, "Paso 1: cristales de Eter Oscuro destruidos" );
	register_step( "activar_electricidad", &step_power_on, "Paso 2: electricidad activada" );
	register_step( "activar_balizas", &step_beacons, "Paso 3: las 3 balizas estan activas" );
	register_step( "sobrevivir_helicoptero", &step_survive_heli_round, "Paso 4: ronda superada junto al helicoptero" );

	if ( !level flag::exists( "eegg_complete" ) )
	{
		level flag::init( "eegg_complete" );
	}

	level thread run_steps();
}

//*****************************************************************************
// NUCLEO REUTILIZABLE
//*****************************************************************************

// Anade un paso al final de la cadena y crea su flag "eegg_step_<N>_done".
function register_step( str_name, func_step, str_log )
{
	s_step = SpawnStruct();
	s_step.str_name = str_name;
	s_step.func_step = func_step;
	s_step.str_log = str_log;
	s_step.n_index = level.montecalo_eegg_steps.size + 1;
	s_step.str_flag = "eegg_step_" + s_step.n_index + "_done";

	if ( !level flag::exists( s_step.str_flag ) )
	{
		level flag::init( s_step.str_flag );
	}

	level.montecalo_eegg_steps[ level.montecalo_eegg_steps.size ] = s_step;
	return s_step;
}

function private run_steps()
{
	level endon( "end_game" );

	level flag::wait_till( "initial_blackscreen_passed" );

	log( "Easter Egg iniciado (" + level.montecalo_eegg_steps.size + " pasos)" );

	foreach ( s_step in level.montecalo_eegg_steps )
	{
		log( "Esperando paso " + s_step.n_index + ": " + s_step.str_name );

		b_ok = level [[ s_step.func_step ]]();

		if ( !IS_TRUE( b_ok ) )
		{
			log( "Paso " + s_step.n_index + " (" + s_step.str_name + ") no disponible: Easter Egg detenido" );
			return;
		}

		level flag::set( s_step.str_flag );
		log( s_step.str_log );
	}

	level flag::set( "eegg_complete" );
	level notify( "montecalo_eegg_complete" );
	log( "Easter Egg completado" );
	IPrintLnBold( "Has desvelado el secreto de Montecalo!" );

	if ( isdefined( level.montecalo_eegg_reward_func ) )
	{
		level thread [[ level.montecalo_eegg_reward_func ]]();
	}
}

function private log( str_msg )
{
/#
	PrintLn( EEGG_LOG_PREFIX + str_msg );
#/
}

// Espera un flag de forma segura: si nadie lo ha creado, devuelve false.
function private wait_for_flag( str_flag )
{
	if ( !level flag::exists( str_flag ) )
	{
		log( "El flag '" + str_flag + "' no existe" );
		return false;
	}

	level flag::wait_till( str_flag );
	return true;
}

//*****************************************************************************
// PASO 1 - Cristales de Eter Oscuro (_zm_montecalo_crystals.gsc)
// "crystals_destroyed" se activa al romper el ultimo cristal (o directamente si el
// mapa no tiene cristales colocados).
//*****************************************************************************

function private step_destroy_crystals()
{
	return wait_for_flag( "crystals_destroyed" );
}

//*****************************************************************************
// PASO 2 - Electricidad (_zm_montecalo_power.gsc / prefab power_switch)
//*****************************************************************************

function private step_power_on()
{
	return wait_for_flag( "power_on" );
}

//*****************************************************************************
// PASO 3 - Balizas
// Radiant: trigger_use, targetname "eegg_beacon", script_int 1..3.
// Hay que activarlas en orden (1 -> 2 -> 3).
//*****************************************************************************

function private step_beacons()
{
	a_beacons = get_beacons();
	if ( !isdefined( a_beacons ) )
	{
		return false;
	}

	for ( i = 1; i <= EEGG_BEACON_COUNT; i++ )
	{
		a_beacons[ i ] SetCursorHint( "HINT_NOICON" );
		a_beacons[ i ] SetHintString( "" );
	}

	level.montecalo_eegg_next_beacon = 1;

	for ( i = 1; i <= EEGG_BEACON_COUNT; i++ )
	{
		a_beacons[ i ] thread beacon_think( i );
	}

	while ( level.montecalo_eegg_next_beacon <= EEGG_BEACON_COUNT )
	{
		level waittill( "montecalo_eegg_beacon_activated" );
	}

	level notify( "montecalo_eegg_beacons_done" );
	return true;
}

// Devuelve un array indexado por script_int (1..EEGG_BEACON_COUNT) o undefined
// si falta alguna baliza.
function private get_beacons()
{
	a_ents = GetEntArray( EEGG_BEACON_TARGETNAME, "targetname" );
	if ( !isdefined( a_ents ) || a_ents.size == 0 )
	{
		log( "No hay ningun trigger_use '" + EEGG_BEACON_TARGETNAME + "' en el mapa" );
		return undefined;
	}

	a_beacons = [];
	foreach ( e_beacon in a_ents )
	{
		if ( !isdefined( e_beacon.script_int ) )
		{
			log( "Baliza en " + e_beacon.origin + " sin script_int: se ignora" );
			continue;
		}

		n_id = e_beacon.script_int;
		if ( n_id < 1 || n_id > EEGG_BEACON_COUNT )
		{
			log( "Baliza con script_int " + n_id + " fuera de rango (1.." + EEGG_BEACON_COUNT + "): se ignora" );
			continue;
		}

		if ( isdefined( a_beacons[ n_id ] ) )
		{
			log( "Baliza " + n_id + " duplicada: se usa la primera" );
			continue;
		}

		a_beacons[ n_id ] = e_beacon;
	}

	for ( i = 1; i <= EEGG_BEACON_COUNT; i++ )
	{
		if ( !isdefined( a_beacons[ i ] ) )
		{
			log( "Falta la baliza con script_int " + i );
			return undefined;
		}
	}

	return a_beacons;
}

function private beacon_think( n_id )
{
	level endon( "end_game" );
	level endon( "montecalo_eegg_beacons_done" );

	while ( true )
	{
		self waittill( "trigger", e_player );

		if ( !zm_utility::is_player_valid( e_player ) )
		{
			continue;
		}

		if ( level.montecalo_eegg_next_beacon != n_id )
		{
			e_player PlaySound( "zmb_no_cha_ching" );
			continue;
		}

		break;
	}

	self PlaySound( "zmb_perks_packa_ready" );
	self TriggerEnable( false );

	level.montecalo_eegg_next_beacon++;
	IPrintLnBold( "Baliza " + n_id + "/" + EEGG_BEACON_COUNT + " activada" );
	level notify( "montecalo_eegg_beacon_activated" );
}

//*****************************************************************************
// PASO 4 - Sobrevivir 1 ronda junto al helicoptero (_zm_montecalo_ending.gsc)
// A partir de la siguiente ronda, al terminarla debe haber >= 1 jugador vivo
// (no caido) en el area de extraccion. Si no, se repite en la siguiente.
//*****************************************************************************

function private step_survive_heli_round()
{
	if ( !zm_montecalo_ending::has_exfil_area() )
	{
		log( "Falta heli_exfil_trigger: no se puede comprobar el area del helicoptero" );
		return false;
	}

	IPrintLnBold( "Las balizas guian al helicoptero... resiste una ronda a su lado" );

	while ( true )
	{
		level waittill( "start_of_round" );
		log( "Ronda de helicoptero iniciada" );

		level waittill( "end_of_round" );

		if ( any_player_at_heli() )
		{
			return true;
		}

		log( "Nadie junto al helicoptero al terminar la ronda: se repite" );
		IPrintLnBold( "Nadie resistio junto al helicoptero. Intentalo en la siguiente ronda" );
	}
}

function private any_player_at_heli()
{
	foreach ( e_player in GetPlayers() )
	{
		if ( !zm_utility::is_player_valid( e_player ) )
		{
			continue;
		}

		if ( e_player laststand::player_is_in_laststand() )
		{
			continue;
		}

		if ( zm_montecalo_ending::is_player_in_exfil_area( e_player ) )
		{
			return true;
		}
	}

	return false;
}
