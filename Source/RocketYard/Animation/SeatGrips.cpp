#include "Animation/SeatGrips.h"

#include "Activities/GymStation.h"
#include "Components/SceneComponent.h"
#include "Player/CH_Prisoner.h"
#include "WorkStations/RollingLog.h"
#include "WorkStations/Tuktuk.h"
#include "WorkStations/TuktukShape.h"

namespace RYSeatGrips
{
	/** At ten to two (degrees from 12), where he sees them himself when he looks ahead */
	constexpr double OnRim = 66.0;
	/** Steering of the wheel at which the shoulders have gone along as far as they do */
	constexpr double FullTurn = 75.0;
	/** The two hands on the rail, from the middle of the seat; the same as in Anim_Prisoner_V3_Sit_RideBack */
	constexpr double OnRail[2] = { -16.5, 16.0 };
}

bool FRYSeatGrips::Find(const ACH_Prisoner* Who, FRYSeatGrips& Out)
{
	if (const AGymStation* Gym = AGymStation::SatOn(Who))
	{
		return Gym->FillGrips(Who, Out); // G-124
	}
	if (const ARollingLog* Log = ARollingLog::RiddenBy(Who))
	{
		Log->FillGrips(Who, Out); // G-361
		return true;
	}
	const ATuktuk* Tuktuk = ATuktuk::RiddenBy(Who);
	const int32 Seat = Tuktuk ? Tuktuk->SeatOf(Who) : INDEX_NONE;
	if (Seat < 0 || Seat >= ATuktuk::NumSeats)
	{
		return false;
	}
	const FTransform Frame = Tuktuk->GetRootComponent()->GetComponentTransform();
	Out = FRYSeatGrips();
	Out.Seat = FTransform(Frame.GetRotation(), Frame.TransformPosition(TuktukShape::SeatAt[Seat]));
	Out.Free = Out.Seat.TransformPosition(FVector(-20.0, -19.0, 50.0));
	if (Seat == 0)
	{
		const USceneComponent* Helm = Tuktuk->GetHelm();
		if (!Helm)
		{
			return false;
		}
		const FTransform Wheel = Helm->GetComponentTransform();
		const FQuat HelmAhead = FRotationMatrix::MakeFromZX(TuktukShape::HelmAxis, FVector::ForwardVector).ToQuat();
		const FQuat Turned = (Frame.GetRotation() * HelmAhead).Inverse() * Wheel.GetRotation();
		Out.Steer = FMath::Clamp(static_cast<float>(FMath::UnwindRadians(2.0 * FMath::Atan2(Turned.Z, Turned.W)) / FMath::DegreesToRadians(RYSeatGrips::FullTurn)), -1.f, 1.f);
		for (int32 H = 0; H < 2; ++H)
		{
			const double Side = H == 0 ? 1.0 : -1.0;
			double Sin, Cos;
			FMath::SinCos(&Sin, &Cos, FMath::DegreesToRadians(-Side * RYSeatGrips::OnRim));
			Out.bOn[H] = true;
			Out.At[H] = Wheel.TransformPositionNoScale(FVector(Cos, Sin, 0.0) * TuktukShape::HelmR);
			Out.Thumb[H] = Wheel.TransformVectorNoScale(FVector(-Sin, Cos, 0.0) * Side); // both thumbs up
		}
		return true;
	}
	Out.Slide = 3.f;
	if (Seat == 1)
	{
		Out.bOn[1] = true;
		Out.At[1] = Frame.TransformPosition(TuktukShape::HandleAt);
		Out.Thumb[1] = Frame.TransformVectorNoScale(FVector(0.1, 0.0, 0.995));
		return true;
	}
	for (int32 H = 0; H < 2; ++H)
	{
		Out.bOn[H] = true;
		Out.At[H] = Frame.TransformPosition(TuktukShape::RailAt + FVector(0.0, TuktukShape::SeatAt[Seat].Y + RYSeatGrips::OnRail[H], 0.0));
		Out.Thumb[H] = Frame.TransformVectorNoScale(FVector(0.0, H == 0 ? 1.0 : -1.0, 0.0));
	}
	return true;
}
