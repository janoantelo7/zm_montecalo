#using scripts\codescripts\struct;
#using scripts\shared\array_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_utility;
#using scripts\zm\_zm_montecalo_util;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_craftables;

#define CRAFT_LOG_PREFIX        "[Craft] "
#define CRAFT_PART_STRUCT       "craft_part_spawn"
#define CRAFT_PART_MODEL        "p7_zm_power_up_carpenter"  // placeholder si la pieza no define modelo
#define CRAFT_PART_TRIG_RADIUS  48
#define CRAFT_PART_TRIG_HEIGHT  64
#define CRAFT_PART_SPIN_TIME    4      // segundos por vuelta del modelo de la pieza
#define CRAFT_BUILD_TIME        2.5    // segundos de "construyendo" en la mesa
#define CRAFT_PICKUP_SOUND      "zmb_craftable_pickup"   // alias de los craftables de BO3
#define CRAFT_BUILD_SOUND       "mc_craft_build"

//*****************************************************************************
// CRAFTABLES - Motor generico de piezas y mesas del Taller de Boxes
//
// Receta = id + nombre + mesa (targetname de su trigger_use) + piezas
// + callback on_built. Los modulos de cada objeto (torreta, nitro...) registran
// su receta en su init() con register_recipe() / add_part(); este modulo
// hace el resto:
//   1. Por pieza, busca los script_struct "craft_part_spawn" con
//      script_noteworthy "<receta>_<pieza>", elige 1 al azar por partida y
//      crea alli el modelo + un trigger de recogida.
//   2. Al recogerla: sonido, borra modelo/trigger, inventario compartido
//      level.montecalo_craft_parts[ receta ][ pieza ] y aviso "(X/N)".
//   3. Mesa: hintstring con las piezas que faltan; con todas, se construye
//      (CRAFT_BUILD_TIME), se activa el flag "craft_<receta>_built" y se llama
//      a on_built( a_benches, e_builder ) para que el modulo use la mesa.
//
// Si falta la mesa o algun punto de spawn de una pieza, la receta se
// desactiva con log y el resto del mapa sigue igual.
//
// Uso: init() ANTES de los init() de los modulos que registran recetas, y
// todo DESPUES de zm_usermap::main() y manage_zones().
//*****************************************************************************

function init()
{
	level.montecalo_craft_recipes = [];
	level.montecalo_craft_parts = [];

	level thread setup_all_recipes();
}

//*****************************************************************************
// API PUBLICA
//*****************************************************************************

// Registra una receta. func_on_built se llama sobre level con
// ( a_benches, e_builder ) al construirla.
function register_recipe( str_id, str_name, str_bench_targetname, func_on_built )
{
	s_recipe = SpawnStruct();
	s_recipe.str_id = str_id;
	s_recipe.str_name = str_name;
	s_recipe.str_bench = str_bench_targetname;
	s_recipe.func_on_built = func_on_built;
	s_recipe.a_parts = [];
	s_recipe.str_flag = "craft_" + str_id + "_built";
	s_recipe.b_building = false;

	zm_montecalo_util::init_flag( s_recipe.str_flag );

	level.montecalo_craft_recipes[ str_id ] = s_recipe;
	level.montecalo_craft_parts[ str_id ] = [];
	return s_recipe;
}

// Anade una pieza a una receta. str_model puede ser undefined (placeholder).
function add_part( s_recipe, str_part_id, str_part_name, str_model )
{
	s_part = SpawnStruct();
	s_part.str_id = str_part_id;
	s_part.str_name = str_part_name;
	s_part.str_model = str_model;
	s_part.str_noteworthy = s_recipe.str_id + "_" + str_part_id;

	s_recipe.a_parts[ s_recipe.a_parts.size ] = s_part;
	return s_part;
}

// Numero de piezas de la receta que tiene el equipo.
function get_part_count( str_id )
{
	if ( !isdefined( level.montecalo_craft_parts ) || !isdefined( level.montecalo_craft_parts[ str_id ] ) )
	{
		return 0;
	}

	n_count = 0;
	foreach ( b_have in level.montecalo_craft_parts[ str_id ] )
	{
		if ( IS_TRUE( b_have ) )
		{
			n_count++;
		}
	}
	return n_count;
}

function is_built( str_id )
{
	str_flag = "craft_" + str_id + "_built";
	if ( !level flag::exists( str_flag ) )
	{
		return false;
	}
	return level flag::get( str_flag );
}

//*****************************************************************************
// PREPARACION DE RECETAS
//*****************************************************************************

function private log( str_msg )
{
	zm_montecalo_util::log( CRAFT_LOG_PREFIX, str_msg );
}

function private setup_all_recipes()
{
	level flag::wait_till( "initial_blackscreen_passed" );

	foreach ( s_recipe in level.montecalo_craft_recipes )
	{
		setup_recipe( s_recipe );
	}
}

function private setup_recipe( s_recipe )
{
	a_benches = GetEntArray( s_recipe.str_bench, "targetname" );
	if ( !isdefined( a_benches ) || a_benches.size == 0 )
	{
		log( "Receta '" + s_recipe.str_id + "' desactivada: falta el trigger_use '" + s_recipe.str_bench + "'" );
		return;
	}

	if ( s_recipe.a_parts.size == 0 )
	{
		log( "Receta '" + s_recipe.str_id + "' desactivada: no tiene piezas" );
		return;
	}

	// Validar TODAS las piezas antes de crear nada: o la receta entera o nada.
	a_spawn_points = [];
	foreach ( s_part in s_recipe.a_parts )
	{
		a_structs = get_part_spawns( s_part.str_noteworthy );
		if ( a_structs.size == 0 )
		{
			log( "Receta '" + s_recipe.str_id + "' desactivada: no hay '" + CRAFT_PART_STRUCT + "' con script_noteworthy '" + s_part.str_noteworthy + "'" );
			return;
		}
		a_spawn_points[ s_part.str_id ] = array::random( a_structs );
	}

	foreach ( s_part in s_recipe.a_parts )
	{
		level.montecalo_craft_parts[ s_recipe.str_id ][ s_part.str_id ] = false;
		spawn_part( s_recipe, s_part, a_spawn_points[ s_part.str_id ] );
	}

	foreach ( e_bench in a_benches )
	{
		e_bench SetCursorHint( "HINT_NOICON" );
		e_bench thread bench_think( s_recipe, a_benches );
	}

	level thread bench_hint_updater( s_recipe, a_benches );
	update_bench_hints( s_recipe, a_benches );

	log( "Receta '" + s_recipe.str_id + "' lista (" + s_recipe.a_parts.size + " piezas)" );
}

function private get_part_spawns( str_noteworthy )
{
	a_result = [];

	a_structs = struct::get_array( str_noteworthy, "script_noteworthy" );
	if ( !isdefined( a_structs ) )
	{
		return a_result;
	}

	foreach ( s_spot in a_structs )
	{
		if ( isdefined( s_spot.targetname ) && s_spot.targetname == CRAFT_PART_STRUCT )
		{
			a_result[ a_result.size ] = s_spot;
		}
	}

	return a_result;
}

//*****************************************************************************
// PIEZAS
//*****************************************************************************

function private spawn_part( s_recipe, s_part, s_spot )
{
	// Modelo: el "model" del struct en Radiant > el de la receta > placeholder.
	str_model = CRAFT_PART_MODEL;
	if ( isdefined( s_part.str_model ) && s_part.str_model != "" )
	{
		str_model = s_part.str_model;
	}
	if ( isdefined( s_spot.model ) && s_spot.model != "" )
	{
		str_model = s_spot.model;
	}

	v_angles = ( 0, 0, 0 );
	if ( isdefined( s_spot.angles ) )
	{
		v_angles = s_spot.angles;
	}

	e_model = util::spawn_model( str_model, s_spot.origin, v_angles );
	if ( isdefined( s_spot.script_int ) && s_spot.script_int > 0 )
	{
		e_model SetScale( s_spot.script_int / 100.0 );   // script_int del struct = tamano en %
	}
	e_model thread part_spin();

	e_trig = zm_montecalo_util::spawn_use_trigger( s_spot.origin, CRAFT_PART_TRIG_RADIUS, CRAFT_PART_TRIG_HEIGHT, "Pulsa ^3&&1^7 para recoger: " + s_part.str_name );

	e_trig thread part_think( s_recipe, s_part, e_model );
}

function private part_spin()
{
	self endon( "death" );

	while ( true )
	{
		self RotateYaw( 360, CRAFT_PART_SPIN_TIME );
		self waittill( "rotatedone" );
	}
}

// self = trigger de la pieza
function private part_think( s_recipe, s_part, e_model )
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

	zm_montecalo_util::play_sound_safe( e_player, CRAFT_PICKUP_SOUND );

	if ( isdefined( e_model ) )
	{
		e_model Delete();
	}

	level.montecalo_craft_parts[ s_recipe.str_id ][ s_part.str_id ] = true;
	n_have = get_part_count( s_recipe.str_id );

	IPrintLnBold( "Pieza recogida: " + s_part.str_name + " (" + n_have + "/" + s_recipe.a_parts.size + ")" );
	log( e_player.playername + " recoge '" + s_part.str_noteworthy + "'" );
	level notify( "montecalo_craft_part_picked", s_recipe.str_id, s_part.str_id );

	self Delete();
}

//*****************************************************************************
// MESAS DE CRAFTEO
//*****************************************************************************

function private update_bench_hints( s_recipe, a_benches )
{
	n_total = s_recipe.a_parts.size;
	n_missing = n_total - get_part_count( s_recipe.str_id );

	str_hint = "Pulsa ^3&&1^7 para construir: " + s_recipe.str_name;
	if ( n_missing == 1 )
	{
		str_hint = s_recipe.str_name + ": falta 1 pieza de " + n_total;
	}
	else if ( n_missing > 1 )
	{
		str_hint = s_recipe.str_name + ": faltan " + n_missing + " piezas de " + n_total;
	}

	foreach ( e_bench in a_benches )
	{
		e_bench SetHintString( str_hint );
	}
}

function private bench_hint_updater( s_recipe, a_benches )
{
	level endon( "end_game" );
	level endon( "montecalo_craft_built_" + s_recipe.str_id );

	while ( true )
	{
		level waittill( "montecalo_craft_part_picked", str_recipe_id );

		if ( str_recipe_id == s_recipe.str_id && !s_recipe.b_building )
		{
			update_bench_hints( s_recipe, a_benches );
		}
	}
}

// self = trigger_use de la mesa
function private bench_think( s_recipe, a_benches )
{
	level endon( "end_game" );
	level endon( "montecalo_craft_built_" + s_recipe.str_id );

	while ( true )
	{
		self waittill( "trigger", e_player );

		if ( !zm_utility::is_player_valid( e_player ) )
		{
			continue;
		}

		if ( s_recipe.b_building || level flag::get( s_recipe.str_flag ) )
		{
			continue;
		}

		if ( get_part_count( s_recipe.str_id ) < s_recipe.a_parts.size )
		{
			e_player PlaySound( "zmb_no_cha_ching" );
			continue;
		}

		break;
	}

	build_recipe( s_recipe, a_benches, e_player );
}

function private build_recipe( s_recipe, a_benches, e_player )
{
	s_recipe.b_building = true;

	foreach ( e_bench in a_benches )
	{
		e_bench SetHintString( "Construyendo " + s_recipe.str_name + "..." );
	}
	zm_montecalo_util::play_sound_safe( e_player, CRAFT_BUILD_SOUND );

	wait( CRAFT_BUILD_TIME );

	s_recipe.b_building = false;
	level flag::set( s_recipe.str_flag );
	IPrintLnBold( s_recipe.str_name + " construida en el Taller de Boxes!" );
	log( "'" + s_recipe.str_id + "' construida por " + e_player.playername );

	if ( isdefined( s_recipe.func_on_built ) )
	{
		level thread [[ s_recipe.func_on_built ]]( a_benches, e_player );
	}

	level notify( "montecalo_craft_built", s_recipe.str_id );
	// Ultimo: corta los hilos de mesa de esta receta (incluido este).
	level notify( "montecalo_craft_built_" + s_recipe.str_id );
}
