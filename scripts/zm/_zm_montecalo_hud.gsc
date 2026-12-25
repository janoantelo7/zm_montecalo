#using scripts\shared\callbacks_shared;
#using scripts\shared\flag_shared;
#using scripts\shared\hud_util_shared;
#using scripts\shared\util_shared;
#using scripts\zm\_zm_zonemgr;
#using scripts\zm\_zm_montecalo_util;

#insert scripts\shared\shared.gsh;

#namespace zm_montecalo_hud;

//*****************************************************************************
// HUD - Telemetria y estado del circuito de Montecalo
//
// Muestra de forma limpia y sin solaparse con los demas modulos:
//   1. Zona actual del circuito por jugador (esquina superior izquierda + banner
//      suave centrado arriba al cambiar de zona; incluye indicador [NITRO]).
//   2. Estado de Electricidad/PaP.
//   3. Aviso pulsante de Luna de Sangre durante las rondas de perros.
//   4. Estado de Desafios / Trials (en curso, recompensa lista, recargando).
//   5. Cuenta atras de Extraccion con temporizador nativo SetTimer (MM:SS)
//      para evitar consumo innecesario de configstrings.
//
// No requiere ninguna entidad extra en Radiant.
// Uso: llamar a zm_montecalo_hud::init() en zm_montecalo.gsc DESPUES de
// zm_montecalo_rounds/crystals/ending/trials.
//*****************************************************************************

// --- Posiciones en pantalla (coordinadas con radios en y=130) ----------------
#define HUD_LEFT_X                14
#define HUD_ZONE_CORNER_Y         12
#define HUD_OBJECTIVE_Y           30
#define HUD_BLOOD_MOON_Y          46
#define HUD_TRIAL_CORNER_Y        62

#define HUD_ZONE_BANNER_Y         22
#define HUD_EXFIL_LABEL_Y         64
#define HUD_EXFIL_TIMER_Y         80
#define HUD_TRIAL_ACTIVE_Y        102
#define HUD_TRIAL_TIMER_Y         118

// --- Tiempos de transicion ---------------------------------------------------
#define HUD_ZONE_POLL_DELAY       0.5
#define HUD_ZONE_BANNER_FADE_IN   0.35
#define HUD_ZONE_BANNER_HOLD      2.2
#define HUD_ZONE_BANNER_FADE_OUT  0.75
#define HUD_ZONE_BANNER_COOLDOWN  2.0

#define HUD_STATUS_POLL_DELAY     0.5
#define HUD_LOG_PREFIX            "[HUD] "

function init()
{
	level.montecalo_hud_enabled = true;

	register_zone_display_names();

	callback::on_spawned( &on_player_spawned );
	callback::on_disconnect( &on_player_disconnect );

	level thread server_hud_main();
}

//*****************************************************************************
// TABLA DE NOMBRES DE ZONA (editar aqui si se anaden o renombran zonas)
//*****************************************************************************

function private register_zone_display_names()
{
	level.montecalo_zone_names = [];
	level.montecalo_zone_names[ "start_zone" ]           = "CURVA SUR";
	level.montecalo_zone_names[ "curva_sur_zone" ]       = "CURVAS TECNICAS";
	level.montecalo_zone_names[ "recta_meta_zone" ]      = "RECTA DE META";
	level.montecalo_zone_names[ "paddock_central_zone" ] = "PADDOCK CENTRAL";
	level.montecalo_zone_names[ "carretera_heli_zone" ]  = "CARRETERA";
	level.montecalo_zone_names[ "pap_cabin_zone" ]       = "CABINA DE CONTROL";
	level.montecalo_zone_names[ "castillo_zone" ]        = "CASTILLO DE VIMIANZO";
}

function get_zone_display_name( str_zone )
{
	if ( !isdefined( str_zone ) )
	{
		return undefined;
	}

	if ( isdefined( level.montecalo_zone_names ) && isdefined( level.montecalo_zone_names[ str_zone ] ) )
	{
		return level.montecalo_zone_names[ str_zone ];
	}

	return str_zone;
}

//*****************************************************************************
// HUD POR JUGADOR: ZONA ACTUAL + BANNER AL ENTRAR + INDICADOR [NITRO]
//*****************************************************************************

function private on_player_spawned()
{
	if ( !IS_TRUE( self.montecalo_hud_started ) )
	{
		self.montecalo_hud_started = true;
		self thread player_zone_hud_think();
	}
}

function private on_player_disconnect()
{
	self destroy_player_hud();
}

function private destroy_player_hud()
{
	if ( isdefined( self.montecalo_hud_zone_corner ) )
	{
		self.montecalo_hud_zone_corner Destroy();
		self.montecalo_hud_zone_corner = undefined;
	}

	if ( isdefined( self.montecalo_hud_zone_banner ) )
	{
		self.montecalo_hud_zone_banner Destroy();
		self.montecalo_hud_zone_banner = undefined;
	}
}

function private create_player_corner_hud( e_player )
{
	hud_elem = e_player hud::createFontString( "objective", 1.35 );
	hud_elem.horzAlign = "user_left";
	hud_elem.vertAlign = "user_top";
	hud_elem.alignX = "left";
	hud_elem.alignY = "top";
	hud_elem.x = HUD_LEFT_X;
	hud_elem.y = HUD_ZONE_CORNER_Y;
	hud_elem.alpha = 0;
	hud_elem.color = ( 0.90, 0.96, 0.95 );
	hud_elem.glowColor = ( 0.05, 0.65, 0.52 );
	hud_elem.glowAlpha = 0.25;
	hud_elem.foreground = true;
	hud_elem.hidewheninmenu = true;
	return hud_elem;
}

function private create_player_banner_hud( e_player )
{
	hud_elem = e_player hud::createFontString( "objective", 1.85 );
	hud_elem.horzAlign = "center";
	hud_elem.vertAlign = "top";
	hud_elem.alignX = "center";
	hud_elem.alignY = "top";
	hud_elem.x = 0;
	hud_elem.y = HUD_ZONE_BANNER_Y;
	hud_elem.alpha = 0;
	hud_elem.color = ( 0.95, 0.98, 0.97 );
	hud_elem.glowColor = ( 0.06, 0.72, 0.56 );
	hud_elem.glowAlpha = 0.35;
	hud_elem.foreground = true;
	hud_elem.hidewheninmenu = true;
	return hud_elem;
}

function private player_zone_hud_think()
{
	self endon( "disconnect" );

	level flag::wait_till( "initial_blackscreen_passed" );

	self.montecalo_hud_zone_corner = create_player_corner_hud( self );
	self.montecalo_hud_zone_banner = create_player_banner_hud( self );

	self thread cleanup_player_hud_on_end();

	str_last_zone = "";
	str_last_corner_text = "";
	b_last_nitro = false;
	n_next_banner_time = 0;

	while ( true )
	{
		if ( level flag::exists( "end_game" ) && level flag::get( "end_game" ) )
		{
			break;
		}

		str_zone = zm_zonemgr::get_zone_from_position( self.origin + ( 0, 0, 32 ), true );
		str_display = get_zone_display_name( str_zone );
		b_nitro = IS_TRUE( self.montecalo_nitro_active );

		if ( isdefined( str_display ) )
		{
			str_corner = str_display;
			if ( b_nitro )
			{
				str_corner = str_display + "  [NITRO]";
			}

			if ( str_corner != str_last_corner_text )
			{
				str_last_corner_text = str_corner;
				self.montecalo_hud_zone_corner SetText( str_corner );
				self.montecalo_hud_zone_corner.alpha = 0.88;
			}

			if ( b_nitro != b_last_nitro )
			{
				b_last_nitro = b_nitro;
				if ( b_nitro )
				{
					self.montecalo_hud_zone_corner.color = ( 0.25, 0.96, 0.82 );
				}
				else
				{
					self.montecalo_hud_zone_corner.color = ( 0.90, 0.96, 0.95 );
				}
			}

			if ( str_zone != str_last_zone )
			{
				str_last_zone = str_zone;
				n_now = GetTime();
				if ( n_now >= n_next_banner_time )
				{
					n_next_banner_time = n_now + Int( HUD_ZONE_BANNER_COOLDOWN * 1000 );
					self thread show_zone_banner( str_display );
				}
			}
		}

		wait( HUD_ZONE_POLL_DELAY );
	}
}

function private show_zone_banner( str_display )
{
	self notify( "montecalo_hud_zone_banner_restart" );
	self endon( "montecalo_hud_zone_banner_restart" );
	self endon( "disconnect" );
	level endon( "end_game" );

	hud_banner = self.montecalo_hud_zone_banner;
	if ( !isdefined( hud_banner ) )
	{
		return;
	}

	hud_banner SetText( str_display );
	hud_banner.alpha = 0;
	hud_banner FadeOverTime( HUD_ZONE_BANNER_FADE_IN );
	hud_banner.alpha = 0.95;

	wait( HUD_ZONE_BANNER_FADE_IN + HUD_ZONE_BANNER_HOLD );

	if ( !isdefined( hud_banner ) )
	{
		return;
	}

	hud_banner FadeOverTime( HUD_ZONE_BANNER_FADE_OUT );
	hud_banner.alpha = 0;
}

function private cleanup_player_hud_on_end()
{
	self endon( "disconnect" );
	level waittill( "end_game" );
	self destroy_player_hud();
}

//*****************************************************************************
// HUD GLOBAL DEL SERVIDOR: ELECTRICIDAD/PAP, LUNA DE SANGRE, DESAFIOS, EXTRACCION
//*****************************************************************************

function private create_left_server_hud( n_y, n_scale )
{
	hud_elem = hud::createServerFontString( "objective", n_scale );
	hud_elem.horzAlign = "user_left";
	hud_elem.vertAlign = "user_top";
	hud_elem.alignX = "left";
	hud_elem.alignY = "top";
	hud_elem.x = HUD_LEFT_X;
	hud_elem.y = n_y;
	hud_elem.alpha = 0;
	hud_elem.foreground = true;
	hud_elem.hidewheninmenu = true;
	return hud_elem;
}

function private server_hud_main()
{
	level flag::wait_till( "initial_blackscreen_passed" );

	// Esperar un instante para que watch_crystals() cuente las copas del mapa
	wait( 0.25 );

	level.montecalo_hud_objective = create_left_server_hud( HUD_OBJECTIVE_Y, 1.18 );
	level.montecalo_hud_blood_moon = create_left_server_hud( HUD_BLOOD_MOON_Y, 1.25 );
	level.montecalo_hud_trial_corner = create_left_server_hud( HUD_TRIAL_CORNER_Y, 1.15 );

	level thread objective_hud_think();
	level thread blood_moon_hud_think();
	level thread trial_corner_hud_think();
	level thread cleanup_server_hud_on_end();

	zm_montecalo_util::log( HUD_LOG_PREFIX, "HUD del circuito inicializado" );
}

function private cleanup_server_hud_on_end()
{
	level waittill( "end_game" );

	if ( isdefined( level.montecalo_hud_objective ) )
	{
		level.montecalo_hud_objective Destroy();
		level.montecalo_hud_objective = undefined;
	}
	if ( isdefined( level.montecalo_hud_blood_moon ) )
	{
		level.montecalo_hud_blood_moon Destroy();
		level.montecalo_hud_blood_moon = undefined;
	}
	if ( isdefined( level.montecalo_hud_trial_corner ) )
	{
		level.montecalo_hud_trial_corner Destroy();
		level.montecalo_hud_trial_corner = undefined;
	}

	clear_trial_hud();
	stop_exfil_countdown();
}

// --- 1) Electricidad / Pack-a-Punch ------------------------------------------

function private objective_hud_think()
{
	level endon( "end_game" );

	str_last = "";

	while ( isdefined( level.montecalo_hud_objective ) )
	{
		b_power = false;
		if ( level flag::exists( "power_on" ) && level flag::get( "power_on" ) )
		{
			b_power = true;
		}

		str_text = "";
		v_color = ( 0.85, 0.85, 0.85 );

		if ( b_power )
		{
			str_tp = "";
			if ( isdefined( level.montecalo_tp_state ) )
			{
				str_tp = level.montecalo_tp_state;
			}
			if ( str_tp == "ready" )
			{
				str_text = "PaP: Listo (carpa oeste)";
				v_color = ( 0.22, 0.92, 0.72 );
			}
			else if ( str_tp == "linking" )
			{
				str_text = "PaP: Activa el receptor del Bar";
				v_color = ( 0.98, 0.82, 0.22 );
			}
			else if ( str_tp == "in_cabin" )
			{
				str_text = "PaP: En Cabina de Control";
				v_color = ( 0.45, 0.88, 1.0 );
			}
			else if ( str_tp == "cooldown" )
			{
				str_text = "PaP: Enfriandose...";
				v_color = ( 0.92, 0.48, 0.30 );
			}
			else
			{
				str_text = "PaP: Enlaza carpa oeste y Bar";
				v_color = ( 0.22, 0.92, 0.72 );
			}
		}
		else
		{
			str_text = "Electricidad: Desactivada";
			v_color = ( 0.90, 0.68, 0.28 );
		}

		if ( str_text != str_last )
		{
			str_last = str_text;
			level.montecalo_hud_objective.color = v_color;
			level.montecalo_hud_objective SetText( str_text );
			level.montecalo_hud_objective.alpha = 0.88;
		}

		wait( HUD_STATUS_POLL_DELAY );
	}
}

// --- 2) Aviso de Luna de Sangre (pulsa en rojo carmesi durante rondas perro) -

function private blood_moon_hud_think()
{
	level endon( "end_game" );

	hud_bm = level.montecalo_hud_blood_moon;
	hud_bm.color = ( 0.96, 0.16, 0.16 );
	hud_bm.glowColor = ( 0.85, 0.04, 0.04 );
	hud_bm.glowAlpha = 0.45;
	hud_bm SetText( "LUNA DE SANGRE" );
	hud_bm.alpha = 0;

	while ( isdefined( level.montecalo_hud_blood_moon ) )
	{
		if ( !IS_TRUE( level.montecalo_blood_moon_active ) )
		{
			level waittill( "montecalo_blood_moon_start" );
		}

		level thread pulse_blood_moon_hud();
		level waittill( "montecalo_blood_moon_end" );

		level notify( "montecalo_hud_blood_moon_stop_pulse" );
		if ( isdefined( level.montecalo_hud_blood_moon ) )
		{
			level.montecalo_hud_blood_moon FadeOverTime( 0.6 );
			level.montecalo_hud_blood_moon.alpha = 0;
		}
	}
}

function private pulse_blood_moon_hud()
{
	level endon( "montecalo_hud_blood_moon_stop_pulse" );
	level endon( "end_game" );

	while ( isdefined( level.montecalo_hud_blood_moon ) )
	{
		level.montecalo_hud_blood_moon FadeOverTime( 0.8 );
		level.montecalo_hud_blood_moon.alpha = 1.0;
		wait( 0.85 );

		if ( !isdefined( level.montecalo_hud_blood_moon ) )
		{
			return;
		}

		level.montecalo_hud_blood_moon FadeOverTime( 0.8 );
		level.montecalo_hud_blood_moon.alpha = 0.55;
		wait( 0.85 );
	}
}

// --- 3) Estado persistente de Desafios / Trials en esquina superior izq ------

function private trial_corner_hud_think()
{
	level endon( "end_game" );

	str_last = "";

	while ( isdefined( level.montecalo_hud_trial_corner ) )
	{
		b_active = level flag::exists( "trial_active" ) && level flag::get( "trial_active" );
		b_reward = level flag::exists( "trial_reward_ready" ) && level flag::get( "trial_reward_ready" );
		b_cool = level flag::exists( "trial_cooldown" ) && level flag::get( "trial_cooldown" );

		str_text = "";
		v_color = ( 0.80, 0.90, 0.95 );
		n_alpha = 0;

		if ( b_active && isdefined( level.montecalo_trial_current ) )
		{
			str_text = "Desafio: " + level.montecalo_trial_current.str_name;
			v_color = ( 0.30, 0.90, 1.0 );
			n_alpha = 0.90;
		}
		else if ( b_reward )
		{
			str_text = "Recompensa de Desafio lista en el terminal!";
			v_color = ( 1.0, 0.85, 0.22 );
			n_alpha = 0.95;
		}
		else if ( b_cool )
		{
			str_text = "Terminal de Desafios recargando...";
			v_color = ( 0.66, 0.68, 0.72 );
			n_alpha = 0.75;
		}
		else if ( isdefined( level.montecalo_trials_completed ) && level.montecalo_trials_completed > 0 )
		{
			str_text = "Desafios completados: " + level.montecalo_trials_completed;
			v_color = ( 0.70, 0.82, 0.78 );
			n_alpha = 0.72;
		}

		if ( str_text != str_last )
		{
			str_last = str_text;
			if ( str_text == "" )
			{
				level.montecalo_hud_trial_corner.alpha = 0;
			}
			else
			{
				level.montecalo_hud_trial_corner.color = v_color;
				level.montecalo_hud_trial_corner SetText( str_text );
				level.montecalo_hud_trial_corner.alpha = n_alpha;
			}
		}

		wait( HUD_STATUS_POLL_DELAY );
	}
}

//*****************************************************************************
// API PUBLICA PARA DESAFIOS ACTIVOS Y CUENTA ATRAS DE EXTRACCION
// (Evita duplicar elementos HUD con _zm_montecalo_trials y _zm_montecalo_ending)
//*****************************************************************************

// Muestra o actualiza el marcador centrado del Desafio activo (y=102).
function update_trial_hud( str_text )
{
	if ( !isdefined( level.montecalo_hud_trial_active ) )
	{
		hud_t = zm_montecalo_util::create_server_hud( HUD_TRIAL_ACTIVE_Y, 1.55 );
		hud_t.color = ( 0.35, 0.92, 1.0 );
		hud_t.glowColor = ( 0.05, 0.45, 0.65 );
		hud_t.glowAlpha = 0.35;
		level.montecalo_hud_trial_active = hud_t;
		level.montecalo_hud_trial_active_last = "";
	}

	if ( str_text != level.montecalo_hud_trial_active_last )
	{
		level.montecalo_hud_trial_active_last = str_text;
		level.montecalo_hud_trial_active SetText( str_text );
	}
}

// Cuenta atras del Desafio activo con SetTimer nativo (debajo del marcador).
// Se llama UNA vez al empezar el reto: el motor descuenta solo, sin SetText
// cada segundo (cada texto distinto gasta un configstring y, tras varias
// partidas de retos, el servidor puede caer con "configstring overflow").
function start_trial_timer( n_seconds )
{
	if ( !isdefined( level.montecalo_hud_trial_timer ) )
	{
		hud_tmr = zm_montecalo_util::create_server_hud( HUD_TRIAL_TIMER_Y, 1.35 );
		hud_tmr.color = ( 0.35, 0.92, 1.0 );
		level.montecalo_hud_trial_timer = hud_tmr;
	}

	level.montecalo_hud_trial_timer SetTimer( n_seconds );
}

function clear_trial_hud()
{
	if ( isdefined( level.montecalo_hud_trial_active ) )
	{
		level.montecalo_hud_trial_active Destroy();
		level.montecalo_hud_trial_active = undefined;
	}
	if ( isdefined( level.montecalo_hud_trial_timer ) )
	{
		level.montecalo_hud_trial_timer Destroy();
		level.montecalo_hud_trial_timer = undefined;
	}
	level.montecalo_hud_trial_active_last = undefined;
}

// Inicia o cambia de fase la cuenta atras de Extraccion con SetTimer nativo (MM:SS).
// b_boarding = false -> fase aguante (dorado); true -> fase embarque (verde).
function start_exfil_countdown( str_label, n_seconds, b_boarding )
{
	if ( !isdefined( level.montecalo_hud_exfil_label ) )
	{
		hud_lbl = zm_montecalo_util::create_server_hud( HUD_EXFIL_LABEL_Y, 1.45 );
		hud_lbl.glowAlpha = 0.40;
		level.montecalo_hud_exfil_label = hud_lbl;
	}

	if ( !isdefined( level.montecalo_hud_exfil_timer ) )
	{
		hud_tmr = zm_montecalo_util::create_server_hud( HUD_EXFIL_TIMER_Y, 1.85 );
		hud_tmr.glowAlpha = 0.45;
		level.montecalo_hud_exfil_timer = hud_tmr;
	}

	if ( IS_TRUE( b_boarding ) )
	{
		v_col = ( 0.28, 1.0, 0.45 );
		v_glow = ( 0.06, 0.65, 0.20 );
	}
	else
	{
		v_col = ( 1.0, 0.80, 0.22 );
		v_glow = ( 0.80, 0.35, 0.05 );
	}

	level.montecalo_hud_exfil_label.color = v_col;
	level.montecalo_hud_exfil_label.glowColor = v_glow;
	level.montecalo_hud_exfil_label SetText( str_label );
	level.montecalo_hud_exfil_label.alpha = 1;

	level.montecalo_hud_exfil_timer.color = v_col;
	level.montecalo_hud_exfil_timer.glowColor = v_glow;
	level.montecalo_hud_exfil_timer SetTimer( n_seconds );
	level.montecalo_hud_exfil_timer.alpha = 1;
}

function stop_exfil_countdown()
{
	if ( isdefined( level.montecalo_hud_exfil_label ) )
	{
		level.montecalo_hud_exfil_label Destroy();
		level.montecalo_hud_exfil_label = undefined;
	}

	if ( isdefined( level.montecalo_hud_exfil_timer ) )
	{
		level.montecalo_hud_exfil_timer Destroy();
		level.montecalo_hud_exfil_timer = undefined;
	}
}
