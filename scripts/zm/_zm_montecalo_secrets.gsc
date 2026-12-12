#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_util;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_secrets;

// --- Cancion secreta -----------------------------------------------------------
#define MUSIC_EE_TARGETNAME      "montecalo_music_ee"
#define MUSIC_EE_ALIAS           ""      // alias de la cancion (vacio = fallback nativo)
#define MUSIC_EE_CONFIRM_SOUND   "zmb_perks_packa_ready"
#define MUSIC_EE_FALLBACK_SOUND  "zmb_perks_packa_ready"
#define MUSIC_EE_POINTS          1000

// --- Radios de lore ------------------------------------------------------------
#define RADIO_TARGETNAME         "montecalo_lore_radio"
#define RADIO_STATIC_SOUND       ""      // alias de estatica (vacio = sin sonido)
#define RADIO_LINE_DELAY         3.5     // segundos entre frases
#define RADIO_HUD_Y              130

#define SECRETS_LOG_PREFIX       "[Secrets] "

//*****************************************************************************
// SECRETS - Secretos de exploracion
//
// 1. CANCION SECRETA: N trigger_use "montecalo_music_ee" (pensado para 3).
//    Cada uno se activa una sola vez; con todos: cancion (MUSIC_EE_ALIAS o
//    fallback nativo + mensaje), flag "music_ee_activated" y puntos al equipo.
//
// 2. RADIOS DE LORE: trigger_use "montecalo_lore_radio" con script_int 1..N.
//    Cada radio reproduce su cinta (tabla en build_lore_tapes()) frase a frase
//    en el HUD. Solo una radio habla a la vez (level.montecalo_radio_busy).
//    Cuenta las cintas unicas escuchadas: "Cinta de Lore X/N descubierta".
//    Con todas: flag "lore_all_heard".
//
// Sin entidades en Radiant: log y return seguro.
// Uso: init() DESPUES de zm_usermap::main() y manage_zones().
//*****************************************************************************

function init()
{
	zm_montecalo_util::init_flag( "music_ee_activated" );
	zm_montecalo_util::init_flag( "lore_all_heard" );

	level.montecalo_radio_busy = false;
	level.montecalo_lore_heard = [];
	level.montecalo_lore_heard_count = 0;

	build_lore_tapes();

	level thread setup_music_ee();
	level thread setup_lore_radios();
}

function private log( str_msg )
{
	zm_montecalo_util::log( SECRETS_LOG_PREFIX, str_msg );
}

//*****************************************************************************
// CANCION SECRETA
//*****************************************************************************

function private setup_music_ee()
{
	level endon( "end_game" );

	level flag::wait_till( "initial_blackscreen_passed" );

	a_objects = GetEntArray( MUSIC_EE_TARGETNAME, "targetname" );
	if ( !isdefined( a_objects ) || a_objects.size == 0 )
	{
		log( "No hay trigger_use '" + MUSIC_EE_TARGETNAME + "': cancion secreta desactivada" );
		return;
	}

	level.montecalo_music_ee_total = a_objects.size;
	level.montecalo_music_ee_found = 0;

	foreach ( e_object in a_objects )
	{
		e_object SetCursorHint( "HINT_NOICON" );
		e_object SetHintString( "" );   // es un secreto: sin texto
		e_object thread music_object_think();
	}

	log( "Cancion secreta lista (" + a_objects.size + " objetos)" );
}

// self = trigger_use del objeto
function private music_object_think()
{
	level endon( "end_game" );

	while ( true )
	{
		self waittill( "trigger", e_player );

		if ( zm_utility::is_player_valid( e_player ) )
		{
			break;
		}
	}

	self TriggerEnable( false );
	zm_montecalo_util::play_sound_safe( e_player, MUSIC_EE_CONFIRM_SOUND );

	level.montecalo_music_ee_found++;
	log( "Objeto musical " + level.montecalo_music_ee_found + "/" + level.montecalo_music_ee_total );

	if ( level.montecalo_music_ee_found >= level.montecalo_music_ee_total )
	{
		play_secret_song();
	}
}

function private play_secret_song()
{
	level flag::set( "music_ee_activated" );
	level notify( "montecalo_music_ee_activated" );

	foreach ( e_player in GetPlayers() )
	{
		if ( MUSIC_EE_ALIAS != "" )
		{
			e_player PlayLocalSound( MUSIC_EE_ALIAS );
		}
		else
		{
			e_player PlayLocalSound( MUSIC_EE_FALLBACK_SOUND );
		}
	}

	zm_montecalo_util::give_team_points( MUSIC_EE_POINTS );
	IPrintLnBold( "Una melodia lejana suena por la megafonia del circuito... +" + MUSIC_EE_POINTS + " puntos" );
	log( "Cancion secreta activada" );
}

//*****************************************************************************
// RADIOS DE LORE
//*****************************************************************************

// Tabla de cintas: level.montecalo_lore_tapes[ script_int ] = struct con
// titulo y frases. Para anadir una cinta: una llamada mas a add_tape().
function private build_lore_tapes()
{
	level.montecalo_lore_tapes = [];

	add_tape( 1, "Cinta 1 - Dra. Ines Valcarcel", array(
		"Diario de la Dra. Ines Valcarcel, Grupo 935. Dia 3 en el circuito de Montecalo.",
		"Los militares han convertido los boxes en laboratorio. Nadie pregunta por que aqui.",
		"El primer cristal de Eter Oscuro aparecio bajo la recta de meta. Vibra como un motor al ralenti.",
		"Si lo acercas a las luces del paddock, parpadean al ritmo de un corazon.",
		"Requiem quiere resultados antes de fin de mes. Yo quiero entender que estamos despertando."
	) );

	add_tape( 2, "Cinta 2 - Capitan Ruiz", array(
		"Capitan Ruiz, escolta de Requiem. Informe de seguridad, perimetro del circuito.",
		"Tres hombres de la guardia nocturna no volvieron de la curva sur. Solo encontramos sus linternas.",
		"Los cientificos dicen que los cristales no son peligrosos si nadie los toca. Mienten.",
		"He ordenado reforzar la valla y apuntar los focos de las torres hacia dentro, no hacia fuera.",
		"Si alguien escucha esto: no os acerqueis al paddock cuando el cielo se ponga rojo."
	) );

	add_tape( 3, "Cinta 3 - Dra. Ines Valcarcel", array(
		"Valcarcel. Dia 19. El cristal grande se fracturo durante la prueba de carga.",
		"El Eter salio como niebla. Los que estaban en los boxes cayeron... y despues se levantaron.",
		"No respiran. No sienten dolor. Pero siguen el sonido de los motores, como si recordaran.",
		"He visto al Dr. Kessler hablar con los cristales. Dice que le contestan.",
		"Si destruimos los fragmentos pequenos quiza la energia se disperse. Quiza. No tengo tiempo de probarlo."
	) );

	add_tape( 4, "Cinta 4 - Canal de evacuacion", array(
		"Aqui Halcon Dos, aproximandonos al circuito de Montecalo por la carretera nacional.",
		"Veo bengalas en el paddock. Hay supervivientes haciendo senales desde la recta.",
		"Algo golpea el rotor de cola... perdemos presion, repito, perdemos presion.",
		"Nos vamos a estrellar junto a la valla norte. Si alguien recupera la radio, el helicoptero aun puede volar.",
		"Solo necesitais energia en el circuito... y resistir hasta que arranquen los motores."
	) );
}

function private add_tape( n_id, str_title, a_lines )
{
	s_tape = SpawnStruct();
	s_tape.n_id = n_id;
	s_tape.str_title = str_title;
	s_tape.a_lines = a_lines;
	level.montecalo_lore_tapes[ n_id ] = s_tape;
}

function private setup_lore_radios()
{
	level endon( "end_game" );

	level flag::wait_till( "initial_blackscreen_passed" );

	a_ents = GetEntArray( RADIO_TARGETNAME, "targetname" );
	if ( !isdefined( a_ents ) || a_ents.size == 0 )
	{
		log( "No hay trigger_use '" + RADIO_TARGETNAME + "': radios de lore desactivadas" );
		return;
	}

	a_radios = [];
	foreach ( e_radio in a_ents )
	{
		if ( !isdefined( e_radio.script_int ) )
		{
			log( "Radio en " + e_radio.origin + " sin script_int: se ignora" );
			continue;
		}

		n_id = e_radio.script_int;
		if ( !isdefined( level.montecalo_lore_tapes[ n_id ] ) )
		{
			log( "Radio con script_int " + n_id + " sin cinta en build_lore_tapes(): se ignora" );
			continue;
		}

		if ( isdefined( a_radios[ n_id ] ) )
		{
			log( "Radio " + n_id + " duplicada: se usa la primera" );
			continue;
		}

		a_radios[ n_id ] = e_radio;
	}

	level.montecalo_lore_total = a_radios.size;
	if ( level.montecalo_lore_total == 0 )
	{
		log( "Ninguna radio valida: radios de lore desactivadas" );
		return;
	}

	foreach ( n_id, e_radio in a_radios )
	{
		e_radio SetCursorHint( "HINT_NOICON" );
		e_radio SetHintString( "Pulsa ^3&&1^7 para escuchar la radio" );
		e_radio thread radio_think( n_id );
	}

	log( "Radios de lore listas (" + level.montecalo_lore_total + ")" );
}

// self = trigger_use de la radio. Se puede volver a escuchar.
function private radio_think( n_id )
{
	level endon( "end_game" );

	while ( true )
	{
		self waittill( "trigger", e_player );

		if ( !zm_utility::is_player_valid( e_player ) )
		{
			continue;
		}

		if ( level.montecalo_radio_busy )
		{
			e_player IPrintLnBold( "Otra radio esta transmitiendo..." );
			continue;
		}

		play_tape( self, n_id );
	}
}

function private play_tape( e_radio, n_id )
{
	level.montecalo_radio_busy = true;
	s_tape = level.montecalo_lore_tapes[ n_id ];

	e_radio SetHintString( "" );
	zm_montecalo_util::play_sound_safe( e_radio, RADIO_STATIC_SOUND );

	hud_radio = zm_montecalo_util::create_server_hud( RADIO_HUD_Y, 1.3 );

	foreach ( str_line in s_tape.a_lines )
	{
		hud_radio SetText( "^3" + s_tape.str_title + ":^7 " + str_line );
		wait( RADIO_LINE_DELAY );
	}

	hud_radio Destroy();
	zm_montecalo_util::play_sound_safe( e_radio, RADIO_STATIC_SOUND );
	e_radio SetHintString( "Pulsa ^3&&1^7 para escuchar la radio" );
	level.montecalo_radio_busy = false;

	register_tape_heard( n_id );
}

function private register_tape_heard( n_id )
{
	if ( IS_TRUE( level.montecalo_lore_heard[ n_id ] ) )
	{
		return;
	}

	level.montecalo_lore_heard[ n_id ] = true;
	level.montecalo_lore_heard_count++;

	IPrintLnBold( "Cinta de Lore " + level.montecalo_lore_heard_count + "/" + level.montecalo_lore_total + " descubierta" );
	level notify( "montecalo_lore_tape_heard", n_id );

	if ( level.montecalo_lore_heard_count >= level.montecalo_lore_total )
	{
		level flag::set( "lore_all_heard" );
		log( "Todas las cintas escuchadas" );
	}
}
