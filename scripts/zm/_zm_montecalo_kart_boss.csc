#using scripts\codescripts\struct;
#using scripts\shared\clientfield_shared;
#using scripts\shared\system_shared;
#using scripts\shared\util_shared;

#insert scripts\shared\shared.gsh;
#insert scripts\shared\version.gsh;

#using_animtree( "zm_montecalo_kart" );

#namespace zm_montecalo_kart_boss;

//*****************************************************************************
// MINI-JEFE "EL PILOTO" (lado cliente) - reproduce las animaciones
//
// SetAnim en el servidor no se ve en pantalla sobre estos script_model: hay que
// repetirlo aqui, como hace Treyarch con la trophy, la bouncing betty o las
// torretas. _zm_montecalo_kart_boss.gsc decide que toca y lo manda por
// clientfield. Bits, orden y numeros deben coincidir con ese archivo:
//
//   scriptmover  montecalo_kart_rate  5 bits -> ritmo de la marcha (0..31 = 0..2)
//   scriptmover  montecalo_kart_anim  4 bits -> animacion (get_anim_by_id)
//*****************************************************************************

#define KART_ANIM_COUNT      11
#define KART_ANIM_RATE_STEPS 15.5     // 31 / 2.0

function autoexec __init__sytem__()
{
	system::register( "zm_montecalo_kart_boss", &__init__, undefined, undefined );
}

function __init__()
{
	clientfield::register( "scriptmover", "montecalo_kart_rate", VERSION_SHIP, 5, "int", &cb_kart_rate, !CF_HOST_ONLY, !CF_CALLBACK_ZERO_ON_NEW_ENT );
	clientfield::register( "scriptmover", "montecalo_kart_anim", VERSION_SHIP, 4, "int", &cb_kart_anim, !CF_HOST_ONLY, !CF_CALLBACK_ZERO_ON_NEW_ENT );
}

function private get_anim_by_id( n_id )
{
	switch( n_id )
	{
		case 1:
			return %mc_xa_kart_drive;
		case 2:
			return %mc_xa_kart_drive_l;
		case 3:
			return %mc_xa_kart_drive_r;
		case 4:
			return %mc_xa_kart_death;
		case 5:
			return %mc_xa_kart_pilot_drive;
		case 6:
			return %mc_xa_kart_pilot_drive_l;
		case 7:
			return %mc_xa_kart_pilot_drive_r;
		case 8:
			return %mc_xa_kart_pilot_pain;
		case 9:
			return %mc_xa_kart_pilot_attack;
		case 10:
			return %mc_xa_kart_pilot_eject;
		case 11:
			return %mc_xa_kart_pilot_slump;
	}
	return undefined;
}

// Marcha y curvas van al ritmo de la velocidad; el resto, a velocidad normal
function private is_drive_anim( n_id )
{
	return ( ( n_id >= 1 && n_id <= 3 ) || ( n_id >= 5 && n_id <= 7 ) );
}

function private get_blend_time( n_id )
{
	if ( n_id == 4 || n_id >= 10 )
	{
		return 0.05;
	}
	if ( n_id == 8 || n_id == 9 )
	{
		return 0.1;
	}
	return 0.25;
}

function private get_drive_rate()
{
	if ( isdefined( self.montecalo_kart_rate ) )
	{
		return self.montecalo_kart_rate;
	}
	return 1.0;
}

function cb_kart_rate( n_local_client, n_old, n_new, b_new_ent, b_initial_snap, str_field, b_was_timejump )
{
	self.montecalo_kart_rate = n_new / KART_ANIM_RATE_STEPS;

	// Mismo gesto, otro ritmo: sin reiniciar para que no salte
	if ( isdefined( self.montecalo_kart_anim_id ) && is_drive_anim( self.montecalo_kart_anim_id ) )
	{
		self SetAnim( get_anim_by_id( self.montecalo_kart_anim_id ), 1.0, 0.1, self.montecalo_kart_rate );
	}
}

function cb_kart_anim( n_local_client, n_old, n_new, b_new_ent, b_initial_snap, str_field, b_was_timejump )
{
	self notify( "montecalo_kart_anim" );
	self endon( "montecalo_kart_anim" );
	self endon( "entityshutdown" );

	if ( n_new < 1 || n_new > KART_ANIM_COUNT )
	{
		return;
	}

	// El modelo puede tardar unos frames en existir en el cliente
	self util::waittill_dobj( n_local_client );
	if ( !isdefined( self ) )
	{
		return;
	}

	if ( !self HasAnimTree() )
	{
		self UseAnimTree( #animtree );
	}

	n_blend = get_blend_time( n_new );
	n_rate = 1.0;
	if ( is_drive_anim( n_new ) )
	{
		n_rate = self get_drive_rate();
	}

	if ( isdefined( self.montecalo_kart_anim_id ) && self.montecalo_kart_anim_id != n_new )
	{
		self ClearAnim( get_anim_by_id( self.montecalo_kart_anim_id ), n_blend );
	}

	self.montecalo_kart_anim_id = n_new;
	self SetAnimRestart( get_anim_by_id( n_new ), 1.0, n_blend, n_rate );
}
