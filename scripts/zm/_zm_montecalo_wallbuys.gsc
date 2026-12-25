#using scripts\shared\flag_shared;
#using scripts\zm\_zm_unitrigger;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_wallbuys;

//*****************************************************************************
// WALLBUYS - Zona de compra de las armas de pared
//
// _zm_weapons.gsc saca la zona de compra de la caja del modelo alineada con los
// ejes del mapa: solo sale bien en paredes a 90 o 270 grados. En las demas (la ICR
// de la carpa de boxes, por ejemplo) queda de unas 11 x 10 unidades y pegada al
// muro, y el aviso de compra casi nunca aparece. Aqui todas tienen el mismo tamano.
//*****************************************************************************

#define WALLBUY_WIDTH     64      // a lo largo de la pared
#define WALLBUY_DEPTH     56      // hacia el jugador
#define WALLBUY_HEIGHT    72
#define WALLBUY_OFFSET    22      // del arma al centro de la zona

function init()
{
	level thread resize_triggers();
}

function private resize_triggers()
{
	level endon( "end_game" );

	level flag::wait_till( "initial_blackscreen_passed" );

	if ( !isdefined( level._spawned_wallbuys ) )
	{
		return;
	}

	foreach ( s_wallbuy in level._spawned_wallbuys )
	{
		s_stub = s_wallbuy.trigger_stub;
		if ( !isdefined( s_stub ) )
		{
			continue;
		}

		s_stub.script_width = WALLBUY_WIDTH;
		s_stub.script_length = WALLBUY_DEPTH;
		s_stub.script_height = WALLBUY_HEIGHT;
		s_stub.origin = s_wallbuy.origin - AnglesToRight( s_wallbuy.angles ) * WALLBUY_OFFSET;
		s_stub.radius = undefined;          // se recalcula al registrar

		// Basta con mirar hacia el arma, sin apuntarle justo
		s_stub.require_look_at = false;
		s_stub.require_look_toward = true;

		// Dinamico: no depende de en que zona se registro
		zm_unitrigger::reregister_unitrigger_as_dynamic( s_stub );
	}
}
