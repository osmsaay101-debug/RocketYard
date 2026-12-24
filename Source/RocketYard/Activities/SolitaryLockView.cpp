#include "Activities/SolitaryLockView.h"

#include "Activities/LockPickRules.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Player/CH_Prisoner.h"
#include "UObject/ConstructorHelpers.h"

namespace SolitaryLock
{
	constexpr double PickMin = 196, PickMax = 588; // how far the hand can go along the keyway
	constexpr double HandScale = 16;               // steps per look unit
	constexpr double DriverLen = 62;
	constexpr double SpringTop = 128;              // above the shear line
	constexpr float PinModelCm = 1.5f;             // the key pin's model, stretched to the pin's length
	constexpr float SpringModelCm = 1.6f;
	constexpr float PickCm = 15.f;
	const FVector ViewAt(-3.5f, 37.f, 8.5f);
	const FVector LookAt(6.4f, 0.f, 1.9f);
	constexpr float ViewFov = 39.f;

	constexpr float HopSpeed = 520.f; // steps per second: about nine steps up and back within a quarter of a second

	/** What breaks off a steel pick. No light and no glow: that whites out the whole picture this close (G-137) */
	FRYBurstParams Crumbs()
	{
		FRYBurstParams P = FRYBurstParams::Chips(FLinearColor(0.6f, 0.62f, 0.64f), 6);
		P.SizeCm = 0.16f;
		P.Speed = 45.f;
		P.Gravity = 260.f;
		return P;
	}

	double PinHeight(double Lift) { return (RYLockPick::Shear - RYLockPick::Rest + Lift) * ASolitaryLockView::UnitCm + ASolitaryLockView::ShearZ; }
	double AtStep(double Step) { return ASolitaryLockView::FirstPinX + (Step - RYLockPick::PinX(0)) * ASolitaryLockView::UnitCm; }
}

ASolitaryLockView::ASolitaryLockView()
{
	PrimaryActorTick.bCanEverTick = false;
	SetCanBeDamaged(false);
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Housing = Part(TEXT("Housing"), RootComponent, TEXT("SM_Lock_Housing"));
	PlugRoot = CreateDefaultSubobject<USceneComponent>(TEXT("PlugRoot"));
	PlugRoot->SetupAttachment(RootComponent);
	Plug = Part(TEXT("Plug"), PlugRoot, TEXT("SM_Lock_Plug"));
	Wrench = Part(TEXT("Wrench"), PlugRoot, TEXT("SM_Lock_Wrench"));
	for (int32 i = 0; i < RYLockPick::NumPins; ++i)
	{
		KeyPins.Add(Part(*FString::Printf(TEXT("KeyPin_%d"), i), PlugRoot, TEXT("SM_Lock_KeyPin")));
		DriverPins.Add(Part(*FString::Printf(TEXT("DriverPin_%d"), i), RootComponent, TEXT("SM_Lock_DriverPin")));
		Springs.Add(Part(*FString::Printf(TEXT("Spring_%d"), i), RootComponent, TEXT("SM_Lock_Spring")));
	}
	Pick = Part(TEXT("Pick"), RootComponent, TEXT("SM_Lock_Pick"));
	PickTip = Part(TEXT("PickTip"), RootComponent, TEXT("SM_Lock_PickTip"));

	WorkLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("WorkLight"));
	WorkLight->SetupAttachment(RootComponent);
	WorkLight->SetRelativeLocation(FVector(-9.f, 30.f, 20.f));
	WorkLight->SetIntensityUnits(ELightUnits::Lumens);
	WorkLight->SetIntensity(WorkLumens);
	WorkLight->SetLightColor(FLinearColor(1.f, 0.86f, 0.68f));
	WorkLight->SetAttenuationRadius(80.f);
	WorkLight->SetCastShadows(false);
	WorkLight->SetLightingChannels(false, true, false);
}

UStaticMeshComponent* ASolitaryLockView::Part(const TCHAR* Name, USceneComponent* Parent, const TCHAR* Asset)
{
	UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
	C->SetupAttachment(Parent);
	C->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Tactile/%s.%s"), Asset, Asset)).Object);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->SetCanEverAffectNavigation(false);
	C->SetLightingChannels(true, true, false); // the second one is WorkLight's
	C->SetForcedLodModel(1); // it is always looked at from close by
	return C;
}

FVector ASolitaryLockView::World(double Step, double Height) const
{
	return GetActorTransform().TransformPosition(FVector(SolitaryLock::AtStep(Step), 0.6, Height));
}

void ASolitaryLockView::Sound(ERYProcSfx Sfx, float Volume, float Pitch) const
{
	URYTactileFX::Sound(this, nullptr, Sfx, GetActorLocation(), Volume, Pitch);
}

void ASolitaryLockView::GetView(FVector& OutLocation, FRotator& OutRotation, float& OutFov) const
{
	const FTransform& At = GetActorTransform();
	OutLocation = At.TransformPosition(SolitaryLock::ViewAt);
	OutRotation = (At.TransformPosition(SolitaryLock::LookAt) - OutLocation).Rotation();
	OutFov = SolitaryLock::ViewFov;
}

void ASolitaryLockView::MoveHand(float Right)
{
	HandAt = FMath::Clamp(HandAt + Right * SolitaryLock::HandScale, SolitaryLock::PickMin, SolitaryLock::PickMax);
}

void ASolitaryLockView::FindPin(const RYLockPick::FLogic& Lock, int32& OutPin, int32& OutOffset) const
{
	OutPin = -1;
	OutOffset = 0;
	for (int32 i = 0; i < RYLockPick::NumPins; ++i)
	{
		const double D = PickAt - RYLockPick::PinX(i);
		if (FMath::Abs(D) < RYLockPick::PickReach && !Lock.Pins[i].bSet)
		{
			OutPin = i;
			OutOffset = FMath::RoundToInt32(D * 100.0);
		}
	}
}

void ASolitaryLockView::Show(const RYLockPick::FLogic& Lock, float EndSeconds, float DeltaSeconds)
{
	using namespace SolitaryLock;
	if (Lock.IsFrozen())
	{
		return; // the hit-stop holds the picture too
	}
	const double Dt = FMath::Min(DeltaSeconds, 1.f / 30.f);
	const bool bPlay = Lock.Outcome == 0, bOpen = Lock.Outcome == 1, bBroken = Lock.Outcome == 2;
	Clock += Dt;

	// the pick follows the hand, or stays under the pin it pushes
	const double Target = bPlay && Lock.bHold && Lock.Active >= 0 ? RYLockPick::PinX(Lock.Active) : HandAt;
	PickSpeed += ((Target - PickAt) * 420 - PickSpeed * 34) * Dt;
	PickAt += PickSpeed * Dt;
	Bend.Update(0.f, DeltaSeconds, 3.f, 0.35f);
	Tension = bPlay ? static_cast<float>(Lock.Ten) : FMath::FInterpTo(Tension, bOpen ? 1.f : 0.f, DeltaSeconds, 8.f);

	double Want = 0;
	int32 Under = -1;
	for (int32 i = 0; i < RYLockPick::NumPins; ++i)
	{
		const RYLockPick::FPin& Pin = Lock.Pins[i];
		double Jitter = 0;
		const double Hop = FMath::Max(0.f, SetHop[i].Update(0.f, DeltaSeconds, 7.f, 0.45f));
		if (Pin.bSet)
		{
			PinLift[i] = Pin.Ok + Hop;
		}
		else if (Lock.IsPushed(i))
		{
			PinLift[i] = Pin.L;
			PinSpeed[i] = 0;
			Want = Pin.L;
			if (Lock.IsNear(i))
			{
				Jitter = FMath::Sin(Clock * 95.f) * 0.05;
				TrembleTimer -= DeltaSeconds;
				if (TrembleTimer <= 0.f)
				{
					TrembleTimer = 0.07f;
					Sound(ERYProcSfx::Click, 0.14f, FMath::FRandRange(2.2f, 2.6f));
				}
			}
		}
		else
		{
			// it falls back, bounces, and rides over the pick's tip
			const double Up = bPlay && !Lock.bHold ? RYLockPick::Bump(PickAt - RYLockPick::PinX(i)) : 0;
			Under = Up > 2 ? i : Under;
			PinSpeed[i] -= 1100 * Dt;
			PinLift[i] += PinSpeed[i] * Dt;
			if (PinLift[i] < Up)
			{
				if (PinSpeed[i] < -60)
				{
					Sound(ERYProcSfx::Click, 0.2f, 1.4f);
				}
				PinLift[i] = Up;
				PinSpeed[i] = PinSpeed[i] < -40 ? PinSpeed[i] * -0.28 : 0;
			}
		}
		const double X = AtStep(RYLockPick::PinX(i)) + Jitter;
		const double Bottom = PinHeight(PinLift[i]), Top = Bottom + Pin.Len * UnitCm;
		const double DriverTop = Top + DriverLen * UnitCm, Roof = ShearZ + SpringTop * UnitCm;
		KeyPins[i]->SetRelativeLocation(FVector(X, 0.0, Bottom));
		const double Wide = 1.0 + 0.02 * FMath::Min(Hop, 10.0);
		KeyPins[i]->SetRelativeScale3D(FVector(Wide, Wide, Pin.Len * UnitCm / PinModelCm));
		DriverPins[i]->SetRelativeLocation(FVector(X, 0.0, Top + 0.02));
		Springs[i]->SetRelativeLocation(FVector(X, 0.0, DriverTop));
		Springs[i]->SetRelativeScale3D(FVector(1.0, 1.0, FMath::Max(0.1, Roof - DriverTop) / SpringModelCm));
	}
	if (Under >= 0 && Under != UnderPin)
	{
		Sound(ERYProcSfx::Click, 0.08f, 2.1f); // the tip ticks against each pin it passes
	}
	UnderPin = Under;
	if (Lock.bHold && !Lock.bLock && Lock.Active < 0)
	{
		Want = 5;
	}
	Lift += (Want - Lift) * FMath::Min(1.0, Dt * 30);

	// the tension gives a little more with every pin that is set; then the whole plug turns
	float Turn = PlugTurn.Update(Tension * (2.2f + 0.7f * Lock.NumSet()), DeltaSeconds, 5.f, 0.4f) + FMath::Abs(Bend.Value) * 0.1f;
	if (bOpen)
	{
		const float Share = FMath::Clamp((EndSeconds - 0.35f) / 0.75f, 0.f, 1.f);
		Turn = FMath::Lerp(Turn, 90.f, FMath::InterpEaseInOut(0.f, 1.f, Share, 2.f));
		if (Share >= 1.f && !bTurned)
		{
			bTurned = true;
			Sound(ERYProcSfx::Thud, 1.f, 1.15f);
			Sound(ERYProcSfx::Click, 0.9f, 0.6f);
		}
	}
	PlugRoot->SetRelativeRotation(FRotator(0.f, 0.f, Turn));

	// the pick comes out once it is over; a broken one leaves its tip behind
	const double Out = bPlay ? 0 : FMath::InterpEaseInOut(0.f, 1.f, FMath::Clamp((EndSeconds - 0.1f) / 0.45f, 0.f, 1.f), 2.f) * 9.0;
	const double TipZ = PinHeight(Lift) - 0.05;
	const FVector Tip(AtStep(PickAt) - Out, 0.0, TipZ);
	const float Pitch = FMath::RadiansToDegrees(FMath::Atan2(static_cast<float>(TipZ) - 0.2f, PickCm)) + Bend.Value * 0.12f;
	Pick->SetRelativeLocationAndRotation(Tip, FRotator(Pitch, 0.f, 0.f));
	if (bBroken)
	{
		TipSpeed.Z -= 700.0 * Dt;
		TipAt += TipSpeed * Dt;
		if (TipAt.Z < -1.2)
		{
			TipAt.Z = -1.2; // the bottom of the keyway
			TipSpeed *= -0.3;
		}
		PickTip->SetRelativeLocationAndRotation(TipAt, FRotator(-12.f, 0.f, 0.f));
	}
	else
	{
		PickTip->SetRelativeLocationAndRotation(Tip, FRotator(Pitch, 0.f, 0.f));
		TipAt = Tip;
	}
}

void ASolitaryLockView::React(ACH_Prisoner* Picker, const FRYTaskEvent& Event, const RYLockPick::FLogic& Lock)
{
	const int32 Pin = FMath::Clamp(static_cast<int32>(Event.A), 0, RYLockPick::NumPins - 1);
	const FVector At = World(RYLockPick::PinX(Pin), ShearZ);
	const FVector Out = GetActorRightVector();
	switch (Event.Id)
	{
	case RYLockPick::EvSet:
		Sound(ERYProcSfx::Click, 0.9f, 0.95f + 0.07f * static_cast<float>(Event.B));
		SetHop[Pin].Kick(SolitaryLock::HopSpeed);
		break;
	case RYLockPick::EvStrike:
		PinSpeed[Pin] = -160;
		Bend.Kick(420.f);
		URYTactileFX::CameraKick(Picker, FVector(-0.8f, 0.3f, 0.f), FRotator(0.f, 0.f, 0.8f));
		if (Event.B < RYLockPick::MaxMiss)
		{
			Sound(ERYProcSfx::Strain, 0.6f, 1.35f);
			Sound(ERYProcSfx::Thud, 0.35f, 1.7f);
		}
		break;
	case RYLockPick::EvBreak:
		TipSpeed = FVector(20.0, 0.0, 40.0);
		URYTactileFX::Burst(this, At, Out, SolitaryLock::Crumbs());
		URYTactileFX::CameraKick(Picker, FVector(-1.2f, 0.f, 0.3f), FRotator(0.6f, 0.f, -1.2f));
		Sound(ERYProcSfx::Crack, 0.9f, 1.9f);
		break;
	case RYLockPick::EvOpen:
		Sound(ERYProcSfx::Ratchet, 0.35f, 0.9f);
		break;
	default:
		break;
	}
}
