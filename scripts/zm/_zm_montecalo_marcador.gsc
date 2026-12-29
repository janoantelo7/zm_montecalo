#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;

#insert scripts\shared\shared.gsh;

#precache( "model", "mc_env_cartel_meta_leds" );
#precache( "model", "mc_env_cartel_meta_foco" );
#precache( "model", "mc_env_cartel_cifra_s0" );
#precache( "model", "mc_env_cartel_cifra_s1" );
#precache( "model", "mc_env_cartel_cifra_s2" );
#precache( "model", "mc_env_cartel_cifra_s3" );
#precache( "model", "mc_env_cartel_cifra_s4" );
#precache( "model", "mc_env_cartel_cifra_s5" );
#precache( "model", "mc_env_cartel_cifra_s6" );
#precache( "model", "mc_env_cartel_cifra_s7" );
#precache( "model", "mc_env_cartel_cifra_s8" );
#precache( "model", "mc_env_cartel_cifra_s9" );
#precache( "model", "mc_env_cartel_cifra_g0" );
#precache( "model", "mc_env_cartel_cifra_g1" );
#precache( "model", "mc_env_cartel_cifra_g2" );
#precache( "model", "mc_env_cartel_cifra_g3" );
#precache( "model", "mc_env_cartel_cifra_g4" );
#precache( "model", "mc_env_cartel_cifra_g5" );
#precache( "model", "mc_env_cartel_cifra_g6" );
#precache( "model", "mc_env_cartel_cifra_g7" );
#precache( "model", "mc_env_cartel_cifra_g8" );
#precache( "model", "mc_env_cartel_cifra_g9" );

#namespace zm_montecalo_marcador;

// --- Ajustes (cambiar aqui, no en el codigo) --------------------------------
#define MARCADOR_POWER_DELAY       0.6    // Igual que las farolas (_zm_montecalo_power.gsc)
#define MARCADOR_REFRESH           0.5    // Segundos entre lecturas de las estadisticas
#define MARCADOR_FLICKER_MIN       8      // Entre un fallo del foco y el siguiente
#define MARCADOR_FLICKER_MAX       20
#define MARCADOR_BLACKOUT_CHANCE   12     // % de fallos en los que se apaga 1-2 s

// --- Radiant (los coloca tools/entorno/place_cartel_meta.py) ----------------
#define MARCADOR_LEDS              "mc_meta_leds"    // script_model: pantalla encendida
#define MARCADOR_LAMP              "mc_meta_foco"    // script_model: letrero alumbrado por el foco
#define MARCADOR_DIGIT             "mc_meta_cifra"   // script_model por cifra:
//   script_noteworthy = ronda | bajas | headshots | caidas
//   script_int        = fila * 10 + orden (fila 0..3: Tank, Niko, Richt, Takeo; orden 0 unidades, 1 decenas...)
//                       (BO3 no carga script_count como clave de entidad)

// WAV generado por tools/sonido/gen_cartel_chispa.py
#define MARCADOR_SND_SPARK         "mc_cartel_chispa"

//*****************************************************************************
// MARCADOR DE META - Pantalla y foco del cartel de meta
//
// Apagado hasta que hay electricidad. Despues:
//   - la pantalla muestra la ronda y, por personaje, bajas, headshots y caidas.
//     La fila de un personaje sin jugador se queda en blanco;
//   - el foco central alumbra el letrero y falla de vez en cuando. La pantalla
//     no parpadea, para que se pueda leer siempre.
//
// La luz del foco va pintada en el modelo mc_env_cartel_meta_foco (material
// emisivo): no hay ninguna luz de Radiant ni hace falta exploder.
//*****************************************************************************

function init()
{
	level thread run();
}

function private run()
{
	e_leds = GetEnt( MARCADOR_LEDS, "targetname" );
	e_lamp = GetEnt( MARCADOR_LAMP, "targetname" );
	a_digits = GetEntArray( MARCADOR_DIGIT, "targetname" );

	if ( !isdefined( e_leds ) || !isdefined( e_lamp ) || a_digits.size == 0 )
	{
		/# PrintLn( "[Marcador] Faltan piezas del cartel de meta: ejecutar place_cartel_meta.py" ); #/
		return;
	}

	e_leds Hide();
	e_lamp Hide();
	foreach ( e_digit in a_digits )
	{
		e_digit.montecalo_shown = -1;
		e_digit Hide();
	}

	level flag::wait_till( "power_on" );
	wait( MARCADOR_POWER_DELAY );

	e_leds Show();
	level thread lamp_think( e_lamp );

	while ( true )
	{
		refresh( a_digits );
		wait( MARCADOR_REFRESH );
	}
}

//*****************************************************************************
// PANTALLA
//*****************************************************************************

function private refresh( a_digits )
{
	// Jugador de cada fila, por personaje
	a_rows = [];
	foreach ( e_player in GetPlayers() )
	{
		if ( isdefined( e_player.characterIndex ) )
		{
			a_rows[ e_player.characterIndex ] = e_player;
		}
	}

	foreach ( e_digit in a_digits )
	{
		n_code = 0;
		if ( isdefined( e_digit.script_int ) )
		{
			n_code = Int( e_digit.script_int );
		}
		n_row = Int( n_code / 10 );
		n_place = n_code % 10;

		n_value = undefined;
		if ( e_digit.script_noteworthy == "ronda" )
		{
			n_value = get_round();
		}
		else if ( isdefined( a_rows[ n_row ] ) )
		{
			n_value = get_stat( a_rows[ n_row ], e_digit.script_noteworthy );
		}

		set_digit( e_digit, digit_of( n_value, e_digit.script_noteworthy, n_place ) );
	}
}

function private get_round()
{
	if ( isdefined( level.round_number ) )
	{
		return level.round_number;
	}
	return 0;
}

// Contadores del propio juego (los mismos que ensena el marcador de la partida).
function private get_stat( e_player, str_field )
{
	str_stat = "kills";
	if ( str_field == "headshots" )
	{
		str_stat = "headshots";
	}
	else if ( str_field == "caidas" )
	{
		str_stat = "downs";
	}

	if ( isdefined( e_player.pers ) && isdefined( e_player.pers[ str_stat ] ) )
	{
		return Int( e_player.pers[ str_stat ] );
	}
	return 0;
}

// Cifra 0..9 que toca en la posicion n_place, o -1 si va en blanco.
function private digit_of( n_value, str_field, n_place )
{
	if ( !isdefined( n_value ) )
	{
		return -1;
	}

	// Tope de cada columna: 4 cifras de bajas, 3 de ronda y headshots, 2 de caidas
	n_max = 999;
	if ( str_field == "bajas" )
	{
		n_max = 9999;
	}
	else if ( str_field == "caidas" )
	{
		n_max = 99;
	}
	if ( n_value > n_max )
	{
		n_value = n_max;
	}

	for ( i = 0; i < n_place; i++ )
	{
		n_value = Int( n_value / 10 );
	}

	// Sin ceros a la izquierda
	if ( n_place > 0 && n_value == 0 )
	{
		return -1;
	}
	return n_value % 10;
}

// Solo toca la entidad si la cifra ha cambiado.
function private set_digit( e_digit, n_digit )
{
	if ( e_digit.montecalo_shown == n_digit )
	{
		return;
	}

	if ( n_digit < 0 )
	{
		e_digit Hide();
	}
	else
	{
		str_model = "mc_env_cartel_cifra_s";
		if ( e_digit.script_noteworthy == "ronda" )
		{
			str_model = "mc_env_cartel_cifra_g";
		}
		e_digit SetModel( str_model + n_digit );
		if ( e_digit.montecalo_shown < 0 )
		{
			e_digit Show();
		}
	}
	e_digit.montecalo_shown = n_digit;
}

//*****************************************************************************
// FOCO CENTRAL
//*****************************************************************************

function private lamp_think( e_lamp )
{
	// Arranque: le cuesta encender
	lamp_blinks( e_lamp, 4 );

	while ( true )
	{
		wait( RandomFloatRange( MARCADOR_FLICKER_MIN, MARCADOR_FLICKER_MAX ) );

		lamp_blinks( e_lamp, RandomIntRange( 2, 4 ) );

		if ( RandomInt( 100 ) < MARCADOR_BLACKOUT_CHANCE )
		{
			e_lamp Hide();
			wait( RandomFloatRange( 1, 2 ) );
			lamp_blinks( e_lamp, 1 );
		}
	}
}

// n_blinks cortes breves con su chasquido. Siempre termina encendido.
function private lamp_blinks( e_lamp, n_blinks )
{
	// Por posicion: un modelo escondido no reproduce sonidos
	PlaySoundAtPosition( MARCADOR_SND_SPARK, e_lamp.origin );
	for ( i = 0; i < n_blinks; i++ )
	{
		e_lamp Hide();
		wait( RandomFloatRange( 0.05, 0.15 ) );
		e_lamp Show();
		wait( RandomFloatRange( 0.05, 0.25 ) );
	}
}
