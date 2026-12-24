#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_craftables;
#using scripts\zm\_zm_montecalo_util;

#insert scripts\shared\shared.gsh;

#precache( "fx", "weapon/fx_muz_md_rifle_3p" );

#namespace zm_montecalo_sentry;

// --- Receta ------------------------------------------------------------------
#define SENTRY_RECIPE_ID         "sentry"
#define SENTRY_BENCH             "craft_bench_sentry"
#define SENTRY_GUN_TARGETNAME    "montecalo_sentry_gun"
#define SENTRY_TRIG_TARGETNAME   "montecalo_sentry_trigger"

// --- Ajustes de uso -----------------------------------------------------------
#define SENTRY_COST              1000
#define SENTRY_DURATION          45     // segundos activa
#define SENTRY_COOLDOWN          60     // segundos de recarga tras apagarse

// --- Ajustes de combate -------------------------------------------------------
#define SENTRY_RANGE             1200   // radio maximo de deteccion (unidades)
#define SENTRY_EYE_HEIGHT        40     // altura del "canon" sobre el origen del modelo
#define SENTRY_TARGET_HEIGHT     48     // a que altura del zombi apunta
#define SENTRY_SCAN_INTERVAL     0.25   // espera entre escaneos sin objetivo
#define SENTRY_TURN_TIME         0.2    // segundos para girar hacia el objetivo
#define SENTRY_YAW_OFFSET        0      // corrige el eje del modelo si no mira a +X
#define SENTRY_USE_PITCH         0      // 0 = solo gira en horizontal (el modelo lleva las patas)
#define SENTRY_BURST_SHOTS       5
#define SENTRY_SHOT_INTERVAL     0.1
#define SENTRY_BURST_PAUSE       0.3
#define SENTRY_DAMAGE            150    // dano minimo por disparo
#define SENTRY_DAMAGE_FRACTION   0.2    // o este % de la vida maxima del zombi si es mayor
#define SENTRY_WEAPON            "ar_standard"
#define SENTRY_FIRE_SOUND        "wpn_ar_standard_fire"   // "" para silenciar
#define SENTRY_FLASH_FX_KEY      "montecalo_sentry_flash" // clave de level._effect[]
#define SENTRY_LOG_PREFIX        "[Sentry] "

//*****************************************************************************
// SENTRY - Torreta Automatica de Boxes (receta "sentry")
//
// Piezas: battery, barrel, sensor. Mesa: craft_bench_sentry.
// Construida, se activa pagando SENTRY_COST en montecalo_sentry_trigger:
// la torreta (script_model montecalo_sentry_gun) dispara SENTRY_DURATION s
// a los zombis en rango y con linea de vision, acreditando las bajas al
// jugador que la activo, y despues recarga SENTRY_COOLDOWN s.
//
// sentry_combat() es publica: _zm_montecalo_traps.gsc la usa para la Torreta de
// la Chicane, que se compra en sus paneles sin construir nada.
//
// Uso: init() DESPUES de zm_montecalo_craftables::init().
//*****************************************************************************

function init()
{
	level._effect[ SENTRY_FLASH_FX_KEY ] = "weapon/fx_muz_md_rifle_3p";

	s_recipe = zm_montecalo_craftables::register_recipe( SENTRY_RECIPE_ID, "Torreta de Boxes", SENTRY_BENCH, &on_sentry_built );
	zm_montecalo_craftables::add_part( s_recipe, "battery", "Bateria", undefined );
	zm_montecalo_craftables::add_part( s_recipe, "barrel",  "Canon",   undefined );
	zm_montecalo_craftables::add_part( s_recipe, "sensor",  "Sensor",  undefined );

	zm_montecalo_util::init_flag( "sentry_active" );

	level thread sentry_main();
}

function private log( str_msg )
{
	zm_montecalo_util::log( SENTRY_LOG_PREFIX, str_msg );
}

// Callback de la receta: la mesa solo indica donde esta la torreta.
function private on_sentry_built( a_benches, e_builder )
{
	foreach ( e_bench in a_benches )
	{
		e_bench SetHintString( "Torreta construida: activala en su montaje de Boxes" );
	}
}

//*****************************************************************************
// CICLO DE LA TORRETA
//*****************************************************************************

function private sentry_main()
{
	level endon( "end_game" );

	level flag::wait_till( "initial_blackscreen_passed" );

	e_gun = GetEnt( SENTRY_GUN_TARGETNAME, "targetname" );
	e_trig = GetEnt( SENTRY_TRIG_TARGETNAME, "targetname" );

	if ( !isdefined( e_gun ) )
	{
		log( "Falta el script_model '" + SENTRY_GUN_TARGETNAME + "': torreta desactivada" );
		return;
	}
	if ( !isdefined( e_trig ) )
	{
		log( "Falta el trigger_use '" + SENTRY_TRIG_TARGETNAME + "': torreta desactivada" );
		return;
	}

	e_gun.v_base_angles = e_gun.angles;
	e_trig SetCursorHint( "HINT_NOICON" );
	e_trig SetHintString( "Construye la torreta en el Taller de Boxes" );

	level flag::wait_till( "craft_" + SENTRY_RECIPE_ID + "_built" );

	while ( true )
	{
		e_trig SetHintString( "Pulsa ^3&&1^7 para activar la Torreta [Coste: " + SENTRY_COST + "]" );

		e_owner = wait_for_activation( e_trig );

		e_trig SetHintString( "Torreta activa" );
		level flag::set( "sentry_active" );
		IPrintLnBold( "Torreta de Boxes activa durante " + SENTRY_DURATION + " segundos!" );
		log( e_owner.playername + " activa la torreta" );

		sentry_combat( e_gun, e_owner, SENTRY_DURATION, SENTRY_RANGE );

		level flag::clear( "sentry_active" );
		e_gun RotateTo( e_gun.v_base_angles, 0.5 );
		IPrintLnBold( "Torreta sin energia: recargando " + SENTRY_COOLDOWN + "s" );

		e_trig SetHintString( "Torreta recargando..." );
		wait( SENTRY_COOLDOWN );
	}
}

function private wait_for_activation( e_trig )
{
	while ( true )
	{
		e_trig waittill( "trigger", e_player );

		if ( zm_montecalo_util::try_buy( e_player, SENTRY_COST ) )
		{
			return e_player;
		}
	}
}

//*****************************************************************************
// COMBATE
//*****************************************************************************

// Dispara durante n_duration s a lo que haya a menos de n_range y a la vista.
// BLOQUEA hasta que acaba. e_owner recibe puntos y bajas; con undefined, el
// atacante es la propia torreta y nadie se lleva nada (como una trampa).
function sentry_combat( e_gun, e_owner, n_duration, n_range )
{
	n_end_time = GetTime() + ( n_duration * 1000 );
	v_eye = e_gun.origin + ( 0, 0, SENTRY_EYE_HEIGHT );
	w_weapon = GetWeapon( SENTRY_WEAPON );

	while ( GetTime() < n_end_time )
	{
		e_target = find_target( e_gun, v_eye, n_range );
		if ( !isdefined( e_target ) )
		{
			wait( SENTRY_SCAN_INTERVAL );
			continue;
		}

		aim_at( e_gun, v_eye, e_target );
		fire_burst( e_gun, v_eye, e_target, e_owner, w_weapon, n_end_time );
		wait( SENTRY_BURST_PAUSE );
	}
}

// Zombi vivo mas cercano dentro de n_range y con linea de vision.
function private find_target( e_gun, v_eye, n_range )
{
	a_ai = GetAISpeciesArray( "axis", "all" );
	if ( !isdefined( a_ai ) || a_ai.size == 0 )
	{
		return undefined;
	}

	n_range_sq = n_range * n_range;
	e_best = undefined;
	n_best_sq = n_range_sq;

	foreach ( e_ai in a_ai )
	{
		if ( !isdefined( e_ai ) || !IsAlive( e_ai ) )
		{
			continue;
		}

		n_dist_sq = DistanceSquared( v_eye, e_ai.origin );
		if ( n_dist_sq > n_best_sq )
		{
			continue;
		}

		if ( !SightTracePassed( v_eye, get_aim_point( e_ai ), false, e_gun ) )
		{
			continue;
		}

		e_best = e_ai;
		n_best_sq = n_dist_sq;
	}

	return e_best;
}

function private get_aim_point( e_ai )
{
	return e_ai.origin + ( 0, 0, SENTRY_TARGET_HEIGHT );
}

function private aim_at( e_gun, v_eye, e_target )
{
	v_angles = VectorToAngles( get_aim_point( e_target ) - v_eye );
	n_pitch = 0;
	if ( SENTRY_USE_PITCH )
	{
		n_pitch = v_angles[0];
	}
	e_gun RotateTo( ( n_pitch, v_angles[1] + SENTRY_YAW_OFFSET, 0 ), SENTRY_TURN_TIME );
	wait( SENTRY_TURN_TIME );
}

function private fire_burst( e_gun, v_eye, e_target, e_owner, w_weapon, n_end_time )
{
	for ( i = 0; i < SENTRY_BURST_SHOTS; i++ )
	{
		if ( !isdefined( e_target ) || !IsAlive( e_target ) || GetTime() >= n_end_time )
		{
			return;
		}

		v_aim = get_aim_point( e_target );
		zm_montecalo_util::play_sound_safe( e_gun, SENTRY_FIRE_SOUND );
		play_muzzle_flash( v_eye, v_aim );
		damage_target( e_gun, v_eye, e_target, e_owner, w_weapon );

		wait( SENTRY_SHOT_INTERVAL );
	}
}

function private play_muzzle_flash( v_eye, v_aim )
{
	if ( !isdefined( level._effect ) || !isdefined( level._effect[ SENTRY_FLASH_FX_KEY ] ) )
	{
		return;
	}

	PlayFX( level._effect[ SENTRY_FLASH_FX_KEY ], v_eye, VectorNormalize( v_aim - v_eye ) );
}

function private damage_target( e_gun, v_eye, e_target, e_owner, w_weapon )
{
	n_damage = SENTRY_DAMAGE;
	n_max_health = e_target.maxhealth;
	if ( IS_TRUE( e_target.montecalo_is_kart_boss ) )
	{
		// La vida del actor de El Piloto es falsa (100000): se usa la de un zombi
		n_max_health = level.zombie_health;
	}
	if ( isdefined( n_max_health ) )
	{
		n_scaled = Int( n_max_health * SENTRY_DAMAGE_FRACTION );
		if ( n_scaled > n_damage )
		{
			n_damage = n_scaled;
		}
	}

	// Credito de bajas/puntos para quien la activo, si sigue en la partida.
	if ( isdefined( e_owner ) && IsPlayer( e_owner ) )
	{
		e_target DoDamage( n_damage, v_eye, e_owner, e_gun, "none", "MOD_RIFLE_BULLET", 0, w_weapon );
	}
	else
	{
		e_target DoDamage( n_damage, v_eye, e_gun, e_gun, "none", "MOD_RIFLE_BULLET" );
	}
}
