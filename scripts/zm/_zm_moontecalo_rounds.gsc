#using scripts\codescripts\struct;
#using scripts\shared\exploder_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_ai_dogs;
#using scripts\zm\_zm_score;

#insert scripts\shared\shared.gsh;

#namespace zm_moontecalo_rounds;

//*****************************************************************************
// ROUNDS - Configuracion de rondas, Perros Infernales y Luna de Sangre
//
// Responsabilidades:
//   1. Puntos iniciales del jugador.
//   2. Rondas especiales de Perros Infernales (Hellhounds) segun el GDD.
//   3. Ganchos de "Luna de Sangre" durante las rondas de perros:
//      - Exploder de Radiant opcional (niebla roja/verde intensificada).
//      - Notifies de nivel para que otros modulos (FX, audio, CSC) reaccionen.
//   4. Avisos en pantalla en rondas hito (p.ej. ronda 12 = futuro mini-jefe).
//   5. Comandos de desarrollo (solo en modo developer, bloques /# #/).
//
// Uso: llamar a zm_moontecalo_rounds::init() DESPUES de zm_usermap::main().
//*****************************************************************************

// --- Ajustes de balance (cambiar aqui, no en el codigo) ---------------------
#define MOONTECALO_STARTING_POINTS     500
#define MOONTECALO_DOG_ROUNDS_ENABLED  1
#define MOONTECALO_MILESTONE_EVERY     5
#define MOONTECALO_MINIBOSS_ROUND      12

// Nombre del exploder de Radiant para la niebla de Luna de Sangre.
// Si no existe en el mapa, la llamada no tiene efecto.
#define MOONTECALO_BLOOD_MOON_EXPLODER "fx_moontecalo_blood_moon"

function init()
{
	level.player_starting_points = MOONTECALO_STARTING_POINTS;

	if ( MOONTECALO_DOG_ROUNDS_ENABLED )
	{
		enable_hellhound_rounds();
	}

	level thread watch_blood_moon();
	level thread watch_round_milestones();

	/#
	level thread dev_commands_think();
	#/
}

//*****************************************************************************
// PERROS INFERNALES
//*****************************************************************************

function private enable_hellhound_rounds()
{
	// zm_usermap::main() puede haber activado ya los perros (segun el ajuste
	// "allowdogs" del gametype). Evitamos lanzar dos veces el tracker de rondas.
	if ( IS_TRUE( level.dog_rounds_enabled ) )
	{
		return;
	}

	level.dog_rounds_allowed = 1;
	zm_ai_dogs::enable_dog_rounds();
}

//*****************************************************************************
// LUNA DE SANGRE (rondas de perros)
//*****************************************************************************

function private watch_blood_moon()
{
	level flag::wait_till( "initial_blackscreen_passed" );

	// El flag "dog_round" lo crea _zm_ai_dogs. Si los perros no estan activos
	// en esta partida, no hay nada que vigilar.
	if ( !level flag::exists( "dog_round" ) )
	{
		return;
	}

	while ( true )
	{
		level flag::wait_till( "dog_round" );
		blood_moon_start();

		level flag::wait_till_clear( "dog_round" );
		blood_moon_stop();
	}
}

function private blood_moon_start()
{
	level.moontecalo_blood_moon_active = true;

	exploder::exploder( MOONTECALO_BLOOD_MOON_EXPLODER );
	IPrintLnBold( "La Luna de Sangre se alza sobre Montecalo..." );

	// Gancho para otros modulos (FX de cristales, audio de radio, CSC...)
	level notify( "moontecalo_blood_moon_start" );
}

function private blood_moon_stop()
{
	level.moontecalo_blood_moon_active = false;

	exploder::stop_exploder( MOONTECALO_BLOOD_MOON_EXPLODER );

	level notify( "moontecalo_blood_moon_end" );
}

//*****************************************************************************
// RONDAS HITO
//*****************************************************************************

function private watch_round_milestones()
{
	level flag::wait_till( "initial_blackscreen_passed" );

	while ( true )
	{
		level waittill( "start_of_round" );

		n_round = level.round_number;
		if ( !isdefined( n_round ) )
		{
			continue;
		}

		if ( n_round == MOONTECALO_MINIBOSS_ROUND )
		{
			trigger_miniboss_hook();
		}
		else if ( ( n_round % MOONTECALO_MILESTONE_EVERY ) == 0 )
		{
			IPrintLnBold( "Ronda " + n_round + ": el Eter Oscuro se intensifica" );
		}
	}
}

// Gancho limpio del mini-jefe (GDD: Panzer Soldat / Mangler desde la ronda 12).
// Un modulo futuro asigna level.moontecalo_miniboss_spawn_func = &mi_funcion;
// que recibe un array de structs de spawn (targetname "moontecalo_miniboss_spawn").
// Solo se dispara una vez por partida. Sin spawn_func no se muestra ningun aviso.
function private trigger_miniboss_hook()
{
	if ( IS_TRUE( level.moontecalo_miniboss_triggered ) )
	{
		return;
	}
	level.moontecalo_miniboss_triggered = true;

	a_spawns = struct::get_array( "moontecalo_miniboss_spawn", "targetname" );

	level notify( "moontecalo_miniboss_round", a_spawns );

	if ( isdefined( level.moontecalo_miniboss_spawn_func ) )
	{
		IPrintLnBold( "Algo grande se acerca por la carretera..." );
		level thread [[ level.moontecalo_miniboss_spawn_func ]]( a_spawns );
	}
	else
	{
		/# IPrintLn( "moontecalo: ronda de mini-jefe sin spawn_func asignada" ); #/
	}
}

//*****************************************************************************
// COMANDOS DE DESARROLLO (solo developer 1/2, se eliminan en build normal)
//
//   /set moontecalo_dev_points <n>   -> da <n> puntos a todos los jugadores
//   /set moontecalo_dev_power 1      -> activa el flag power_on (solo afecta a
//                                       los modulos Montecalo: focos, trampa,
//                                       compuerta PaP, extraccion; las perks
//                                       siguen necesitando el interruptor real)
//   /set moontecalo_dev_crystals 1   -> desbloquea el PaP (pap_unlocked)
//*****************************************************************************

/#
function private dev_commands_think()
{
	SetDvar( "moontecalo_dev_points", "0" );
	SetDvar( "moontecalo_dev_power", "0" );
	SetDvar( "moontecalo_dev_crystals", "0" );

	level flag::wait_till( "initial_blackscreen_passed" );

	while ( true )
	{
		n_points = GetDvarInt( "moontecalo_dev_points" );
		if ( n_points > 0 )
		{
			SetDvar( "moontecalo_dev_points", "0" );
			foreach ( e_player in GetPlayers() )
			{
				e_player zm_score::add_to_player_score( n_points );
			}
		}

		if ( GetDvarInt( "moontecalo_dev_power" ) > 0 )
		{
			SetDvar( "moontecalo_dev_power", "0" );
			level flag::set( "power_on" );
		}

		if ( GetDvarInt( "moontecalo_dev_crystals" ) > 0 )
		{
			SetDvar( "moontecalo_dev_crystals", "0" );
			if ( level flag::exists( "pap_unlocked" ) )
			{
				level flag::set( "pap_unlocked" );
			}
		}

		wait( 0.5 );
	}
}
#/
