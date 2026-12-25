#using scripts\shared\flag_shared;
#using scripts\zm\_zm_zonemgr;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_zones;

//*****************************************************************************
// ZONES - Configuracion de adyacencia del circuito de Montecalo
//*****************************************************************************

function zone_init()
{
	if ( !level flag::exists( "always_on" ) )
	{
		level flag::init( "always_on" );
	}
	level flag::set( "always_on" );

	// Conexion inicial desde Spawn (start_zone) hacia las dos rutas del circuito
	zm_zonemgr::add_adjacent_zone( "start_zone", "curva_sur_zone", "enter_curva_sur" );
	zm_zonemgr::add_adjacent_zone( "start_zone", "recta_meta_zone", "enter_recta_meta" );

	// Conexion entre Curva Sur / Curvas Tecnicas y Recta de Meta
	zm_zonemgr::add_adjacent_zone( "curva_sur_zone", "recta_meta_zone", "enter_curva_recta_link" );

	// Acceso al Paddock Central desde ambos lados del circuito
	zm_zonemgr::add_adjacent_zone( "curva_sur_zone", "paddock_central_zone", "enter_paddock_from_curva" );
	zm_zonemgr::add_adjacent_zone( "recta_meta_zone", "paddock_central_zone", "enter_paddock_from_recta" );

	// Atajo por el puente peatonal: cerrado en ambos extremos hasta activar la electricidad (power_on).
	zm_zonemgr::add_adjacent_zone( "start_zone", "paddock_central_zone", "enter_paddock_from_bridge" );

	// Zona 5 (GDD): Carretera Nacional y Helicoptero Estrellado, fuera de la valla.
	// Se accede desde la Recta de Meta por la valla perimetral rota. Aqui esta
	// el trigger de extraccion (heli_exfil_trigger) de _zm_montecalo_ending.gsc,
	// asi que necesita zona propia para que spawneen zombis mientras se extrae.
	zm_zonemgr::add_adjacent_zone( "recta_meta_zone", "carretera_heli_zone", "enter_carretera_heli" );

	// Puerta 8 (salida norte del Bar hacia la carretera general, 750 pts)
	zm_zonemgr::add_adjacent_zone( "start_zone", "carretera_heli_zone", "enter_carretera_bar" );

	// Cabina de Direccion de Carrera (PaP encima del Bar): sin spawners propios;
	// adyacente always_on a start_zone para que los zombis se mantengan activos abajo.
	zm_zonemgr::add_adjacent_zone( "start_zone", "pap_cabin_zone", "always_on" );

	// Carretera del autobus y Castillo de Vimianzo: igual que la cabina, sin spawners. Con alguien
	// alli, start_zone sigue activa y la ronda no se queda sin puntos de aparicion.
	zm_zonemgr::add_adjacent_zone( "start_zone", "castillo_zone", "always_on" );
}
