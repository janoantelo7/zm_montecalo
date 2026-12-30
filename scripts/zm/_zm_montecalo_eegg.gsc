#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\shared\ai\zombie_utility;
#using scripts\zm\_zm_spawner;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_weapons;
#using scripts\zm\_zm_montecalo_kart_boss;
#using scripts\zm\_zm_montecalo_rounds;

#insert scripts\shared\shared.gsh;

#precache( "model", "mc_prop_semaforo_off" );
#precache( "model", "mc_prop_semaforo_red" );
#precache( "model", "mc_prop_semaforo_green" );
#precache( "model", "tag_origin" );

#namespace zm_montecalo_eegg;

#define EEGG_LOG_PREFIX            "[EEGG] "

// --- Ajustes (cambiar aqui, no en el codigo) --------------------------------
#define EEGG_LIGHT_COUNT           3
#define EEGG_TRIALS_NEEDED         3      // Desafios distintos en el terminal
#define EEGG_TRAP_KILLS            15     // Bajas con la trampa electrica de la chicane
#define EEGG_TRAP_KILLS_NOTICE     5      // Aviso cada tantas bajas
#define EEGG_DENIED_COOLDOWN_MS    3000   // Entre avisos de "necesita mas potencia"
#define EEGG_FINALE_DELAY          4      // Segundos entre los semaforos verdes y la Luna

// --- Radiant (los coloca tools/fase3/gen_eegg_gran_premio.py) ---------------
#define EEGG_LIGHT_TRIGGER         "eegg_gp_light"        // trigger_damage, script_int 1..3
#define EEGG_LIGHT_MODEL           "eegg_gp_light_model"  // script_model, mismo script_int
#define EEGG_TRIAL_TERMINAL        "montecalo_trial_terminal"
#define EEGG_TRAP_DAMAGE           "chicane_trap_damage"

#define EEGG_MODEL_RED             "mc_prop_semaforo_red"
#define EEGG_MODEL_GREEN           "mc_prop_semaforo_green"

// WAV generados por tools/sonido/gen_eegg_sounds.py
#define EEGG_SND_RED               "mc_eegg_light_red"
#define EEGG_SND_GREEN             "mc_eegg_light_green"

//*****************************************************************************
// EASTER EGG "GRAN PREMIO DE MONTECALO" (issue #39)
//
// Estilo Kino der Toten: sin cronometros ni mantener pulsado, todo se hace
// jugando. Con la electricidad apagada no reacciona nada. Pasos:
//   1. Disparar con cualquier arma a los 3 semaforos ocultos (Recta, puente y
//      Curva Sur), en cualquier orden: se ponen en rojo.
//   2. Completar 3 Desafios DISTINTOS en el terminal de la Recta.
//   3. Sobrecargar la chicane: 15 zombis eliminados por su trampa electrica.
//   4. Disparar a los 3 semaforos con un arma mejorada (Pack-a-Punch): verde.
//   5. Cae la Luna de Sangre y sale El Piloto reforzado: hay que eliminarlo.
//
// Cada paso es una funcion con su flag "eegg_step_<N>_done". Contrato:
//   - Se llama sobre "level" y BLOQUEA hasta que el paso se cumple.
//   - Devuelve true si el paso se ha completado.
//   - Devuelve false si falta algo de Radiant: el Easter Egg se detiene
//     (log en consola) pero el mapa sigue funcionando con normalidad.
//
// Al terminar: flag "eegg_complete" + level notify "montecalo_eegg_complete" y
// recompensa (level.montecalo_eegg_reward_func). La partida NO acaba.
//
// Uso: zm_montecalo_eegg::init() DESPUES de zm_usermap::main() y manage_zones().
//*****************************************************************************

function init()
{
	level.montecalo_eegg_steps = [];

	register_step( "semaforos_rojos", &step_lights_red, "Paso 1: los 3 semaforos estan en rojo" );
	register_step( "desafios", &step_trials, "Paso 2: desafios distintos completados" );
	register_step( "sobrecarga_chicane", &step_trap_kills, "Paso 3: chicane sobrecargada" );
	register_step( "semaforos_verdes", &step_lights_green, "Paso 4: los 3 semaforos estan en verde" );
	register_step( "luna_y_piloto", &step_finale, "Paso 5: El Piloto reforzado ha caido" );

	if ( !level flag::exists( "eegg_complete" ) )
	{
		level flag::init( "eegg_complete" );
	}

	zm_spawner::register_zombie_death_event_callback( &on_zombie_death );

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

	// Sin electricidad los semaforos no responden (sin ningun aviso en pantalla)
	level flag::wait_till( "power_on" );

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

//*****************************************************************************
// PASOS 1 Y 4 - Semaforos ocultos
// Radiant: por cada semaforo, un trigger_damage "eegg_gp_light" y un
// script_model "eegg_gp_light_model" con el mismo script_int (1..3).
//*****************************************************************************

function private step_lights_red()
{
	return run_lights( false );
}

function private step_lights_green()
{
	IPrintLnBold( "La sobrecarga llega a los semaforos... les falta potencia para dar la salida" );
	return run_lights( true );
}

// b_green = false: cualquier arma los pone en rojo.
// b_green = true: solo un arma del Pack-a-Punch los pone en verde.
function private run_lights( b_green )
{
	a_triggers = get_lights( EEGG_LIGHT_TRIGGER );
	a_models = get_lights( EEGG_LIGHT_MODEL );
	if ( !isdefined( a_triggers ) || !isdefined( a_models ) )
	{
		return false;
	}

	level.montecalo_eegg_lights_hit = 0;

	for ( i = 1; i <= EEGG_LIGHT_COUNT; i++ )
	{
		level thread light_watch( a_triggers[ i ], a_models[ i ], b_green, i );
	}

	while ( level.montecalo_eegg_lights_hit < EEGG_LIGHT_COUNT )
	{
		level waittill( "montecalo_eegg_light_hit" );
	}

	return true;
}

// Devuelve un array indexado por script_int (1..EEGG_LIGHT_COUNT) o undefined
// si falta alguno.
function private get_lights( str_targetname )
{
	a_lights = [];
	foreach ( e_light in GetEntArray( str_targetname, "targetname" ) )
	{
		if ( isdefined( e_light.script_int ) )
		{
			a_lights[ e_light.script_int ] = e_light;
		}
	}

	for ( i = 1; i <= EEGG_LIGHT_COUNT; i++ )
	{
		if ( !isdefined( a_lights[ i ] ) )
		{
			log( "Falta '" + str_targetname + "' con script_int " + i );
			return undefined;
		}
	}

	return a_lights;
}

// Escucha el impacto tanto en el trigger_damage como en el script_model para
// que ningun disparo se pierda entre la colision del modelo y la caja trigger.
function private light_watch( e_trigger, e_model, b_green, n_id )
{
	level endon( "end_game" );

	s_state = SpawnStruct();
	s_state.b_done = false;
	s_state.n_next_denied = 0;
	s_state.e_model = e_model;
	s_state.b_green = b_green;
	s_state.n_id = n_id;

	e_model SetCanDamage( true );
	e_model.maxhealth = 999999;
	e_model.health = 999999;

	e_trigger thread light_damage_listener( s_state, false );
	e_model thread light_damage_listener( s_state, true );

	s_state waittill( "light_activated" );

	e_model SetCanDamage( false );
}

// self = trigger_damage o script_model del semaforo
function private light_damage_listener( s_state, b_is_model )
{
	level endon( "end_game" );
	s_state endon( "light_activated" );

	while ( !s_state.b_done )
	{
		self waittill( "damage", n_damage, e_attacker, v_dir, v_point, str_mod, str_tag, str_model, str_part, w_weapon );

		if ( b_is_model )
		{
			self.health = 999999;
		}

		if ( s_state.b_done )
		{
			return;
		}

		if ( !isdefined( e_attacker ) || !IsPlayer( e_attacker ) )
		{
			continue;
		}

		if ( s_state.b_green )
		{
			if ( !isdefined( w_weapon ) || w_weapon == level.weaponNone )
			{
				w_weapon = e_attacker GetCurrentWeapon();
			}

			if ( !zm_weapons::is_weapon_upgraded( w_weapon ) )
			{
				if ( GetTime() >= s_state.n_next_denied )
				{
					s_state.n_next_denied = GetTime() + EEGG_DENIED_COOLDOWN_MS;
					e_attacker PlaySound( "zmb_no_cha_ching" );
				}
				continue;
			}
		}

		s_state.b_done = true;

		if ( s_state.b_green )
		{
			s_state.e_model SetModel( EEGG_MODEL_GREEN );
			s_state.e_model PlaySound( EEGG_SND_GREEN );
		}
		else
		{
			s_state.e_model SetModel( EEGG_MODEL_RED );
			s_state.e_model PlaySound( EEGG_SND_RED );
		}
		play_sparks( s_state.e_model.origin );

		level.montecalo_eegg_lights_hit++;
		log( "Semaforo " + s_state.n_id + " (" + level.montecalo_eegg_lights_hit + "/" + EEGG_LIGHT_COUNT + ")" );
		level notify( "montecalo_eegg_light_hit" );
		s_state notify( "light_activated" );
		return;
	}
}

// Chispazo breve. Va sobre una entidad propia para poder cortarlo aunque el FX
// sea en bucle.
function private play_sparks( v_origin )
{
	level thread sparks_think( v_origin );
}

function private sparks_think( v_origin )
{
	if ( !isdefined( level._effect[ "elec_sparks_wind" ] ) )
	{
		return;
	}

	e_fx = Spawn( "script_model", v_origin );
	e_fx SetModel( "tag_origin" );
	util::wait_network_frame();
	PlayFXOnTag( level._effect[ "elec_sparks_wind" ], e_fx, "tag_origin" );
	wait( 1.5 );
	e_fx Delete();
}

//*****************************************************************************
// PASO 2 - Desafios distintos (_zm_montecalo_trials.gsc)
// Mientras level.montecalo_eegg_trials_done existe, el terminal no vuelve a
// ofrecer un Desafio que ya este apuntado en el.
//*****************************************************************************

function private step_trials()
{
	a_terminals = GetEntArray( EEGG_TRIAL_TERMINAL, "targetname" );
	if ( a_terminals.size == 0 || !isdefined( level.montecalo_trials ) || level.montecalo_trials.size == 0 )
	{
		log( "No hay terminal de Desafios ('" + EEGG_TRIAL_TERMINAL + "')" );
		return false;
	}

	// Si faltase el volumen de "Control de curva" habria menos Desafios
	n_needed = EEGG_TRIALS_NEEDED;
	if ( level.montecalo_trials.size < n_needed )
	{
		n_needed = level.montecalo_trials.size;
	}

	level.montecalo_eegg_trials_done = [];
	n_done = 0;

	IPrintLnBold( "Semaforos en rojo: demuestra tu nivel en el terminal de la Recta" );

	while ( n_done < n_needed )
	{
		level waittill( "montecalo_trial_completed", str_id );

		if ( !isdefined( str_id ) || isdefined( level.montecalo_eegg_trials_done[ str_id ] ) )
		{
			continue;
		}

		level.montecalo_eegg_trials_done[ str_id ] = true;
		n_done++;
		log( "Desafio '" + str_id + "' (" + n_done + "/" + n_needed + ")" );
	}

	level.montecalo_eegg_trials_done = undefined;
	return true;
}

//*****************************************************************************
// PASO 3 - Sobrecarga de la chicane (_zm_montecalo_traps.gsc)
// El volumen de la trampa electrica es el atacante de sus bajas, asi que basta
// con mirar quien ha matado al zombi. Las bajas se acumulan entre activaciones.
//*****************************************************************************

function private step_trap_kills()
{
	if ( !isdefined( GetEnt( EEGG_TRAP_DAMAGE, "targetname" ) ) )
	{
		log( "No hay trampa electrica en la chicane ('" + EEGG_TRAP_DAMAGE + "')" );
		return false;
	}

	IPrintLnBold( "La parrilla necesita energia: activa la trampa electrica de la chicane" );

	level.montecalo_eegg_trap_kills = 0;
	n_next_notice = EEGG_TRAP_KILLS_NOTICE;

	while ( level.montecalo_eegg_trap_kills < EEGG_TRAP_KILLS )
	{
		level waittill( "montecalo_eegg_trap_kill" );

		if ( level.montecalo_eegg_trap_kills >= n_next_notice && level.montecalo_eegg_trap_kills < EEGG_TRAP_KILLS )
		{
			IPrintLnBold( "Sobrecarga de la chicane: " + level.montecalo_eegg_trap_kills + "/" + EEGG_TRAP_KILLS );
			n_next_notice = n_next_notice + EEGG_TRAP_KILLS_NOTICE;
		}
	}

	level.montecalo_eegg_trap_kills = undefined;
	return true;
}

// Callback de _zm_spawner para cada zombi muerto (self = zombi). Sin esperas.
function private on_zombie_death( e_attacker )
{
	if ( !isdefined( level.montecalo_eegg_trap_kills ) || !isdefined( e_attacker ) )
	{
		return;
	}

	if ( !isdefined( e_attacker.targetname ) || e_attacker.targetname != EEGG_TRAP_DAMAGE )
	{
		return;
	}

	level.montecalo_eegg_trap_kills++;
	level notify( "montecalo_eegg_trap_kill" );
}

//*****************************************************************************
// PASO 5 - Luna de Sangre y El Piloto reforzado
// Sin cronometro. No es una ronda de perros: solo la ambientacion.
//*****************************************************************************

function private step_finale()
{
	wait( EEGG_FINALE_DELAY );
	wait_for_live_round();

	zm_montecalo_rounds::blood_moon_hold();
	wait( 3 );
	IPrintLnBold( "Semaforo en verde... El Piloto vuelve a por su ultima carrera!" );

	level.montecalo_kart_reinforced_killed = false;

	// Si no hay sitio para sacarlo, o desaparece sin que nadie lo elimine, sale otro
	while ( !IS_TRUE( level.montecalo_kart_reinforced_killed ) )
	{
		wait_for_live_round();

		ai_boss = zm_montecalo_kart_boss::spawn_kart_boss( true );
		while ( isdefined( ai_boss ) && IsAlive( ai_boss ) )
		{
			wait( 0.25 );
		}

		if ( !IS_TRUE( level.montecalo_kart_reinforced_killed ) )
		{
			wait( 3 );
		}
	}

	zm_montecalo_rounds::blood_moon_release();
	return true;
}

// Espera a que haya una ronda normal en marcha: ni perros ni la pausa entre
// rondas, para que El Piloto no altere el cambio de ronda.
function private wait_for_live_round()
{
	while ( true )
	{
		b_dogs = level flag::exists( "dog_round" ) && level flag::get( "dog_round" );

		n_left = zombie_utility::get_current_zombie_count();
		if ( isdefined( level.zombie_total ) )
		{
			n_left = n_left + level.zombie_total;
		}

		if ( !b_dogs && n_left > 0 )
		{
			return;
		}

		wait( 1 );
	}
}
