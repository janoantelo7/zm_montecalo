#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\hud_util_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_powerups;
#using scripts\zm\_zm_score;
#using scripts\zm\_zm_spawner;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_hud;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_trials;

// --- Ajustes (cambiar aqui, no en el codigo) --------------------------------
#define TRIAL_TERMINAL_TARGETNAME  "montecalo_trial_terminal"
#define TRIAL_ZONE_TARGETNAME      "montecalo_trial_zone"
#define TRIAL_FIRST_ID             "melee"
#define TRIAL_COST                 500
#define TRIAL_COOLDOWN             30     // segundos tras completar (y recoger) o fallar
#define TRIAL_REWARD_BASE_POINTS   1000   // puntos por jugador en el primer reto superado
#define TRIAL_REWARD_STEP_POINTS   250    // extra por cada reto ya superado
#define TRIAL_REWARD_MAX_POINTS    3000   // tope de la escala
#define TRIAL_LOG_PREFIX           "[Trials] "

// Objetivo (bajas) y tiempo (s) de cada reto
#define TRIAL_HEADSHOT_GOAL        10
#define TRIAL_HEADSHOT_TIME        60
#define TRIAL_MELEE_GOAL           6
#define TRIAL_MELEE_TIME           60
#define TRIAL_ZONE_GOAL            15
#define TRIAL_ZONE_TIME            60
#define TRIAL_SPEED_GOAL           20
#define TRIAL_SPEED_TIME           45

//*****************************************************************************
// TRIALS - Desafios del Circuito
//
// Flujo:
//   1. Un jugador paga TRIAL_COST en el terminal (trigger_use
//      "montecalo_trial_terminal"): el primer reto siempre es TRIAL_FIRST_ID
//      ("Cuerpo a cuerpo") y el resto son aleatorios distintos del anterior.
//      Cuenta las bajas de TODO el equipo.
//   2. Contador en pantalla con progreso y tiempo; aviso a mitad de objetivo.
//   3. EXITO: la recompensa queda pendiente en el terminal. El primer jugador
//      que lo use la recoge para todo el equipo (puntos con escala + power-up).
//      FALLO: mensaje y cooldown.
//   4. Cooldown de TRIAL_COOLDOWN s antes de poder comprar otro reto.
//
// Flags: "trial_active", "trial_cooldown", "trial_reward_ready".
// Notifies: "montecalo_trial_started", "montecalo_trial_kill",
//           "montecalo_trial_completed", "montecalo_trial_failed".
//
// Sin terminal en Radiant: log y el modulo no hace nada. Sin
// "montecalo_trial_zone": el reto de control de zona se quita del pool.
//
// Anadir un reto: una linea add_trial() en build_trial_pool() + su filtro.
// Uso: zm_montecalo_trials::init() DESPUES de zm_usermap::main() y manage_zones().
//*****************************************************************************

function init()
{
	init_flag( "trial_active" );
	init_flag( "trial_cooldown" );
	init_flag( "trial_reward_ready" );

	level.montecalo_trials = [];
	level.montecalo_trial_current = undefined;
	level.montecalo_trial_last_index = -1;
	level.montecalo_eegg_first_offered = false;
	level.montecalo_trial_kills = 0;
	level.montecalo_trials_completed = 0;

	zm_spawner::register_zombie_death_event_callback( &on_zombie_killed );

	level thread setup_terminal();
}

function private init_flag( str_flag )
{
	if ( !level flag::exists( str_flag ) )
	{
		level flag::init( str_flag );
	}
}

function private log( str_msg )
{
	/# PrintLn( TRIAL_LOG_PREFIX + str_msg ); #/
}

//*****************************************************************************
// POOL DE RETOS (tabla uniforme)
//*****************************************************************************

function private build_trial_pool()
{
	add_trial( "headshots", "Tiro limpio",      "bajas a la cabeza",        TRIAL_HEADSHOT_GOAL, TRIAL_HEADSHOT_TIME, &filter_headshot );
	add_trial( "melee",     "Cuerpo a cuerpo",  "bajas cuerpo a cuerpo",    TRIAL_MELEE_GOAL,    TRIAL_MELEE_TIME,    &filter_melee );

	a_zones = GetEntArray( TRIAL_ZONE_TARGETNAME, "targetname" );
	if ( isdefined( a_zones ) && a_zones.size > 0 )
	{
		level.montecalo_trial_zones = a_zones;

		// script_string del trigger = nombre del sitio que se ve en pantalla
		str_where = "la zona marcada";
		if ( isdefined( a_zones[0].script_string ) && a_zones[0].script_string != "" )
		{
			str_where = a_zones[0].script_string;
		}
		add_trial( "zone", "Control de curva", "bajas desde " + str_where, TRIAL_ZONE_GOAL, TRIAL_ZONE_TIME, &filter_zone );
	}
	else
	{
		log( "No hay trigger_multiple '" + TRIAL_ZONE_TARGETNAME + "': reto de zona omitido" );
	}

	add_trial( "speed",     "Vuelta rapida",    "bajas de cualquier tipo",  TRIAL_SPEED_GOAL,    TRIAL_SPEED_TIME,    &filter_any );
}

function private add_trial( str_id, str_name, str_desc, n_goal, n_time, func_filter )
{
	s_trial = SpawnStruct();
	s_trial.str_id = str_id;
	s_trial.str_name = str_name;
	s_trial.str_desc = str_desc;
	s_trial.n_goal = n_goal;
	s_trial.n_time = n_time;
	s_trial.func_filter = func_filter;

	level.montecalo_trials[ level.montecalo_trials.size ] = s_trial;
}

function private find_trial_index( str_id )
{
	for ( i = 0; i < level.montecalo_trials.size; i++ )
	{
		if ( level.montecalo_trials[ i ].str_id == str_id )
		{
			return i;
		}
	}

	return undefined;
}

// Elige el primer reto como TRIAL_FIRST_ID ("Cuerpo a cuerpo"), tanto al
// estrenar el terminal en la partida como al empezar el paso 2 del Easter Egg
// (una sola vez en cada caso, para no atascar si se falla en rondas altas).
// Despues elige al azar evitando repetir el inmediatamente anterior; durante
// el paso 2 del Easter Egg (level.montecalo_eegg_trials_done definido) solo
// salen los que aun no se han superado.
function private pick_trial_index()
{
	n_total = level.montecalo_trials.size;
	if ( n_total == 1 )
	{
		return 0;
	}

	n_first = find_trial_index( TRIAL_FIRST_ID );

	if ( level.montecalo_trial_last_index < 0 && isdefined( n_first ) )
	{
		if ( isdefined( level.montecalo_eegg_trials_done ) )
		{
			level.montecalo_eegg_first_offered = true;
		}
		return n_first;
	}

	a_candidates = [];

	if ( isdefined( level.montecalo_eegg_trials_done ) )
	{
		if ( !IS_TRUE( level.montecalo_eegg_first_offered ) && isdefined( n_first ) && !isdefined( level.montecalo_eegg_trials_done[ TRIAL_FIRST_ID ] ) )
		{
			level.montecalo_eegg_first_offered = true;
			return n_first;
		}

		for ( i = 0; i < n_total; i++ )
		{
			if ( !isdefined( level.montecalo_eegg_trials_done[ level.montecalo_trials[ i ].str_id ] ) )
			{
				a_candidates[ a_candidates.size ] = i;
			}
		}

		if ( a_candidates.size > 0 )
		{
			if ( a_candidates.size > 1 )
			{
				a_non_repeat = [];
				for ( j = 0; j < a_candidates.size; j++ )
				{
					if ( a_candidates[ j ] != level.montecalo_trial_last_index )
					{
						a_non_repeat[ a_non_repeat.size ] = a_candidates[ j ];
					}
				}

				if ( a_non_repeat.size > 0 )
				{
					return array::random( a_non_repeat );
				}
			}

			return array::random( a_candidates );
		}
	}

	for ( i = 0; i < n_total; i++ )
	{
		if ( i != level.montecalo_trial_last_index )
		{
			a_candidates[ a_candidates.size ] = i;
		}
	}

	return array::random( a_candidates );
}

//*****************************************************************************
// FILTROS DE BAJA
// Se llaman sobre "level": ( e_attacker, str_mod, str_hit_loc ) -> bool
// str_mod / str_hit_loc pueden ser undefined.
//*****************************************************************************

function private filter_any( e_attacker, str_mod, str_hit_loc )
{
	return true;
}

function private filter_headshot( e_attacker, str_mod, str_hit_loc )
{
	if ( is_melee_mod( str_mod ) )
	{
		return false;
	}

	if ( isdefined( str_mod ) && str_mod == "MOD_HEAD_SHOT" )
	{
		return true;
	}

	if ( !isdefined( str_hit_loc ) )
	{
		return false;
	}

	if ( str_hit_loc == "head" || str_hit_loc == "helmet" || str_hit_loc == "neck" )
	{
		return true;
	}

	return false;
}

function private filter_melee( e_attacker, str_mod, str_hit_loc )
{
	return is_melee_mod( str_mod );
}

function private filter_zone( e_attacker, str_mod, str_hit_loc )
{
	if ( !isdefined( level.montecalo_trial_zones ) )
	{
		return false;
	}

	foreach ( e_zone in level.montecalo_trial_zones )
	{
		if ( isdefined( e_zone ) && e_attacker IsTouching( e_zone ) )
		{
			return true;
		}
	}

	return false;
}

function private is_melee_mod( str_mod )
{
	if ( !isdefined( str_mod ) )
	{
		return false;
	}

	// MOD_MELEE, MOD_MELEE_WEAPON_BUTT, MOD_MELEE_ASSASSINATE...
	return IsSubStr( str_mod, "MOD_MELEE" );
}

//*****************************************************************************
// SEGUIMIENTO DE BAJAS (callback de muerte de zombi, self = zombi)
//*****************************************************************************

function private on_zombie_killed( e_attacker )
{
	if ( !level flag::get( "trial_active" ) )
	{
		return;
	}

	if ( !isdefined( level.montecalo_trial_current ) )
	{
		return;
	}

	if ( !isdefined( e_attacker ) || !IsPlayer( e_attacker ) )
	{
		return;
	}

	str_mod = self.damagemod;
	str_hit_loc = self.damagelocation;

	s_trial = level.montecalo_trial_current;
	b_counts = level [[ s_trial.func_filter ]]( e_attacker, str_mod, str_hit_loc );
	if ( !IS_TRUE( b_counts ) )
	{
		return;
	}

	level.montecalo_trial_kills++;
	level notify( "montecalo_trial_kill", e_attacker );
}

//*****************************************************************************
// TERMINAL
//*****************************************************************************

function private setup_terminal()
{
	level endon( "end_game" );

	level flag::wait_till( "initial_blackscreen_passed" );

	e_trig = GetEnt( TRIAL_TERMINAL_TARGETNAME, "targetname" );
	if ( !isdefined( e_trig ) )
	{
		log( "No hay trigger_use '" + TRIAL_TERMINAL_TARGETNAME + "': desafios desactivados" );
		return;
	}

	build_trial_pool();
	if ( level.montecalo_trials.size == 0 )
	{
		log( "Pool de desafios vacio: desafios desactivados" );
		return;
	}

	log( "Terminal listo con " + level.montecalo_trials.size + " desafios" );
	e_trig SetCursorHint( "HINT_NOICON" );

	while ( true )
	{
		e_trig SetHintString( "Pulsa ^3&&1^7 para iniciar un Desafio del Circuito [Coste: " + TRIAL_COST + "]" );

		e_player = wait_for_purchase( e_trig );

		b_success = run_trial( e_trig, e_player );

		if ( b_success )
		{
			wait_for_reward_claim( e_trig );
		}

		run_cooldown( e_trig );
	}
}

function private wait_for_purchase( e_trig )
{
	while ( true )
	{
		e_trig waittill( "trigger", e_player );

		if ( !zm_utility::is_player_valid( e_player ) )
		{
			continue;
		}

		if ( e_player.score < TRIAL_COST )
		{
			e_player PlaySound( "zmb_no_cha_ching" );
			continue;
		}

		e_player zm_score::minus_to_player_score( TRIAL_COST );
		e_player PlaySound( "zmb_cha_ching" );
		return e_player;
	}
}

// Devuelve true si el equipo completa el reto a tiempo.
function private run_trial( e_trig, e_buyer )
{
	n_index = pick_trial_index();
	s_trial = level.montecalo_trials[ n_index ];

	level.montecalo_trial_last_index = n_index;
	level.montecalo_trial_current = s_trial;
	level.montecalo_trial_kills = 0;
	level flag::set( "trial_active" );
	level notify( "montecalo_trial_started", s_trial.str_id );

	e_trig SetHintString( "Desafio en curso: " + s_trial.str_name );
	IPrintLnBold( "Desafio: " + s_trial.str_name + " - " + s_trial.n_goal + " " + s_trial.str_desc + " en " + s_trial.n_time + "s" );
	log( e_buyer.playername + " inicia '" + s_trial.str_id + "'" );

	b_use_hud = IS_TRUE( level.montecalo_hud_enabled );
	hud_trial = undefined;
	hud_trial_timer = undefined;
	if ( b_use_hud )
	{
		zm_montecalo_hud::start_trial_timer( s_trial.n_time );
	}
	else
	{
		hud_trial = create_trial_hud( 100 );
		hud_trial_timer = create_trial_hud( 118 );
		hud_trial_timer SetTimer( s_trial.n_time );
	}
	n_end_time = GetTime() + ( s_trial.n_time * 1000 );
	b_half_announced = false;
	b_success = false;

	while ( true )
	{
		n_kills = level.montecalo_trial_kills;

		if ( n_kills >= s_trial.n_goal )
		{
			b_success = true;
			break;
		}

		n_left_ms = n_end_time - GetTime();
		if ( n_left_ms <= 0 )
		{
			break;
		}

		// Solo progreso en el texto (pocos valores distintos); el tiempo lo
		// descuenta un SetTimer aparte para no agotar configstrings.
		str_trial_line = s_trial.str_name + ": " + n_kills + "/" + s_trial.n_goal;
		if ( b_use_hud )
		{
			zm_montecalo_hud::update_trial_hud( str_trial_line );
		}
		else if ( isdefined( hud_trial ) )
		{
			hud_trial SetText( str_trial_line );
		}

		if ( !b_half_announced && ( n_kills * 2 ) >= s_trial.n_goal )
		{
			b_half_announced = true;
			IPrintLnBold( "Desafio a mitad: " + n_kills + "/" + s_trial.n_goal );
		}

		wait( 0.25 );
	}

	if ( b_use_hud )
	{
		zm_montecalo_hud::clear_trial_hud();
	}
	else
	{
		if ( isdefined( hud_trial ) )
		{
			hud_trial Destroy();
		}
		if ( isdefined( hud_trial_timer ) )
		{
			hud_trial_timer Destroy();
		}
	}
	level flag::clear( "trial_active" );
	level.montecalo_trial_current = undefined;

	if ( b_success )
	{
		level.montecalo_trials_completed++;
		level flag::set( "trial_reward_ready" );
		level notify( "montecalo_trial_completed", s_trial.str_id );
		IPrintLnBold( "Desafio completado! Recoge la recompensa en el terminal" );
		log( "'" + s_trial.str_id + "' completado (" + level.montecalo_trials_completed + " en total)" );
		return true;
	}

	level notify( "montecalo_trial_failed", s_trial.str_id );
	IPrintLnBold( "Desafio fallido: " + level.montecalo_trial_kills + "/" + s_trial.n_goal + ". Se acabo el tiempo" );
	log( "'" + s_trial.str_id + "' fallido" );
	return false;
}

function private run_cooldown( e_trig )
{
	level flag::set( "trial_cooldown" );
	e_trig SetHintString( "Terminal recargando..." );

	wait( TRIAL_COOLDOWN );

	level flag::clear( "trial_cooldown" );
}

//*****************************************************************************
// RECOMPENSA (se recoge una sola vez en el terminal, para todo el equipo)
//*****************************************************************************

function private wait_for_reward_claim( e_trig )
{
	n_points = get_reward_points();
	e_trig SetHintString( "Pulsa ^3&&1^7 para recoger la recompensa del Desafio [+" + n_points + " puntos para el equipo]" );

	e_claimer = undefined;
	while ( !isdefined( e_claimer ) )
	{
		e_trig waittill( "trigger", e_player );

		if ( zm_utility::is_player_valid( e_player ) )
		{
			e_claimer = e_player;
		}
	}

	// El flag se limpia ANTES de entregar: ningun otro uso puede duplicarla.
	level flag::clear( "trial_reward_ready" );
	grant_reward( e_claimer, n_points );
}

// Escala: BASE + STEP por cada reto ya superado antes de este, con tope.
function private get_reward_points()
{
	n_points = TRIAL_REWARD_BASE_POINTS + ( TRIAL_REWARD_STEP_POINTS * ( level.montecalo_trials_completed - 1 ) );
	if ( n_points > TRIAL_REWARD_MAX_POINTS )
	{
		n_points = TRIAL_REWARD_MAX_POINTS;
	}
	return n_points;
}

function private grant_reward( e_claimer, n_points )
{
	e_claimer PlaySound( "mc_reward" );

	foreach ( e_player in GetPlayers() )
	{
		if ( zm_utility::is_player_valid( e_player ) )
		{
			e_player zm_score::add_to_player_score( n_points );
		}
	}

	IPrintLnBold( "Recompensa del Desafio: +" + n_points + " puntos para el equipo" );

	str_powerup = pick_reward_powerup();
	if ( isdefined( str_powerup ) )
	{
		log( "Soltando power-up '" + str_powerup + "'" );
		level thread zm_powerups::specific_powerup_drop( str_powerup, e_claimer.origin );
	}
	else
	{
		log( "Ningun power-up de recompensa registrado: solo puntos" );
	}
}

// Power-up aleatorio entre los registrados en el mapa (o undefined).
function private pick_reward_powerup()
{
	if ( !isdefined( level.zombie_powerups ) )
	{
		return undefined;
	}

	a_bag = array( "full_ammo", "double_points", "insta_kill", "carpenter" );
	a_valid = [];
	foreach ( str_powerup in a_bag )
	{
		if ( isdefined( level.zombie_powerups[ str_powerup ] ) )
		{
			a_valid[ a_valid.size ] = str_powerup;
		}
	}

	if ( a_valid.size == 0 )
	{
		return undefined;
	}

	return array::random( a_valid );
}

//*****************************************************************************
// HUD (mismo estilo que el contador de _zm_montecalo_ending.gsc)
//*****************************************************************************

function private create_trial_hud( n_y )
{
	hud_trial = hud::createServerFontString( "objective", 1.6 );
	hud_trial.horzAlign = "center";
	hud_trial.vertAlign = "top";
	hud_trial.alignX = "center";
	hud_trial.alignY = "top";
	hud_trial.y = n_y;
	hud_trial.alpha = 1;
	hud_trial.foreground = true;
	hud_trial.hidewheninmenu = true;
	return hud_trial;
}
