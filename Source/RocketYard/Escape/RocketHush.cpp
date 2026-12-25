// Rocket Yard - G-160: the noise in the rocket silo and the hush
#include "Escape/RocketHush.h"

#include "Components/SpotLightComponent.h"
#include "Tactile/RYTactileFX.h"

namespace RocketHushShow
{
	constexpr float StepEvery = 0.44f;
	constexpr float KeysAt[] = { 1.35f, 1.5f, 1.6f, 2.05f };
	constexpr float KnocksAt[] = { 0.f, 0.32f, 0.64f, 1.25f };
	constexpr int32 LeavingSteps = 5;
	constexpr float BeamLumens = 950.f;
	/** Seconds the light takes to come and to go */
	constexpr float BeamFade = 0.6f;
	/** The light is there this long after his first step */
	constexpr float BeamAfter = 0.9f;
}

const UDataTable* FRocketCrewRow::Table()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	static double AskAgain = 0.0;
	if (!Kept.IsValid() && FPlatformTime::Seconds() >= AskAgain)
	{
		// asked for in every tick: a table that is not there is looked for now and then only
		AskAgain = FPlatformTime::Seconds() + 10.0;
		Kept = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_RocketCrew.DT_RocketCrew"));
	}
	return Kept.Get();
}

const FRocketCrewRow& FRocketCrewRow::Get()
{
	const UDataTable* Rows = Table();
	const FRocketCrewRow* Row = Rows && Rows->GetRowStruct() == StaticStruct() ? Rows->FindRow<FRocketCrewRow>(TEXT("Default"), TEXT("RocketCrew"), false) : nullptr;
	static const FRocketCrewRow Built;
	return Row ? *Row : Built;
}

// ---------------------------------------------------------------------------------------------------------- the rules

void FRYHushLogic::Make(double Now, float Loud)
{
	if (Phase == ERYHush::Calm && Loud > 0.f)
	{
		Noise += Loud;
		LastNoise = Now;
	}
}

ERYHushNews FRYHushLogic::Step(double Now, float DeltaSeconds, bool bAnyone, bool bAllowed, const FRocketCrewRow& Set)
{
	if (!bAllowed || (IsHush() && !bAnyone))
	{
		// the rocket leaves, or nobody is left to be heard
		const bool bWas = IsHush();
		if (Phase != ERYHush::Calm)
		{
			Enter(ERYHush::Calm, Now);
		}
		Noise = 0.f;
		bHeard = false;
		return bWas ? ERYHushNews::CalledOff : ERYHushNews::None;
	}
	const double Gone = Now - Since;
	switch (Phase)
	{
	case ERYHush::Calm:
		if (Noise >= Set.NoiseFull && bAnyone)
		{
			bHeard = false;
			Enter(ERYHush::Steps, Now);
			return ERYHushNews::Steps;
		}
		if (Now - LastNoise > Set.FadeAfter)
		{
			Noise = FMath::Max(0.f, Noise - Set.NoiseFade * DeltaSeconds);
		}
		break;
	case ERYHush::Steps:
	case ERYHush::Knock:
		if (Gone >= (Phase == ERYHush::Steps ? Set.StepsTime : Set.KnockTime))
		{
			Enter(ERYHush::Listen, Now);
			return ERYHushNews::Listen;
		}
		break;
	case ERYHush::Listen:
		if (Gone >= Set.ListenTime)
		{
			Noise = 0.f;
			Enter(ERYHush::Rest, Now);
			return ERYHushNews::Quiet;
		}
		break;
	case ERYHush::Rest:
		if (Gone >= Set.RestTime)
		{
			Enter(ERYHush::Calm, Now);
		}
		break;
	}
	return ERYHushNews::None;
}

ERYHushNews FRYHushLogic::Hear(double Now, const FRocketCrewRow& Set)
{
	if (!Listens(Now, Set))
	{
		return ERYHushNews::None;
	}
	if (bHeard)
	{
		// twice is enough: he cannot find the way in and goes
		Noise = 0.f;
		Enter(ERYHush::Rest, Now);
	}
	else
	{
		bHeard = true;
		Enter(ERYHush::Knock, Now);
	}
	return ERYHushNews::Heard;
}

// ---------------------------------------------------------------------------------------------------------- the show

ARocketHushShow::ARocketHushShow()
{
	bReplicates = false;
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	Beam = CreateDefaultSubobject<USpotLightComponent>(TEXT("Beam"));
	Beam->SetupAttachment(RootComponent);
	Beam->SetMobility(EComponentMobility::Movable);
	Beam->SetIntensityUnits(ELightUnits::Lumens);
	Beam->SetIntensity(0.f);
	Beam->SetAttenuationRadius(2200.f);
	Beam->SetOuterConeAngle(17.f);
	Beam->SetInnerConeAngle(8.f);
	Beam->SetLightColor(FLinearColor(1.f, 0.9f, 0.68f));
	Beam->SetCastShadows(false);
}

void ARocketHushShow::Setup(const FVector& InDoor, const FVector& InMouth, const FVector& InAt)
{
	Door = InDoor;
	Mouth = InMouth;
	At = InAt;
	SetActorLocation(Mouth);
}

void ARocketHushShow::Show(ERYHush InPhase, double InAge)
{
	using namespace RocketHushShow;
	Phase = InPhase;
	Age = static_cast<float>(FMath::Clamp(InAge, 0.0, 600.0));
	// what was over before this machine looked is not played after the fact
	Next = NextKey = 0;
	if (Age > 0.5f)
	{
		Next = Phase == ERYHush::Knock ? UE_ARRAY_COUNT(KnocksAt) : FMath::CeilToInt(Age / StepEvery);
		while (NextKey < UE_ARRAY_COUNT(KeysAt) && KeysAt[NextKey] < Age)
		{
			++NextKey;
		}
		if (Phase == ERYHush::Listen)
		{
			Bright = 1.f;
		}
	}
}

void ARocketHushShow::PlayStep(float Alpha, float Volume)
{
	const FVector Where = FMath::Lerp(Door, Mouth, Alpha) - FVector(0.f, 0.f, 120.f);
	const TCHAR* const Steps[] = { TEXT("/Game/Audio/Player/Footsteps/SFX_Step_Stone_01.SFX_Step_Stone_01"), TEXT("/Game/Audio/Player/Footsteps/SFX_Step_Stone_03.SFX_Step_Stone_03") };
	URYTactileFX::Sound(this, URYTactileFX::FindSound(Steps[Next % 2]), ERYProcSfx::Thud, Where, Volume, FMath::FRandRange(0.78f, 0.88f));
}

void ARocketHushShow::Tick(float DeltaSeconds)
{
	using namespace RocketHushShow;
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;

	bool bLit = Phase == ERYHush::Listen || Phase == ERYHush::Knock;
	switch (Phase)
	{
	case ERYHush::Steps:
		bLit = Age > BeamAfter;
		if (Age >= Next * StepEvery && Next < 6)
		{
			// he comes nearer
			PlayStep(0.2f + 0.1f * Next, 0.7f + 0.1f * Next);
			++Next;
		}
		if (NextKey < UE_ARRAY_COUNT(KeysAt) && Age >= KeysAt[NextKey])
		{
			URYTactileFX::Sound(this, nullptr, NextKey % 2 ? ERYProcSfx::Click : ERYProcSfx::Ratchet, FMath::Lerp(Door, Mouth, 0.7f), 0.5f, 2.f + 0.15f * NextKey);
			++NextKey;
		}
		break;
	case ERYHush::Knock:
		if (Next < UE_ARRAY_COUNT(KnocksAt) && Age >= KnocksAt[Next])
		{
			const FVector Where = FMath::Lerp(Door, Mouth, 0.6f);
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Where, 1.5f, 0.55f);
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Where, 0.5f, 0.6f);
			URYTactileFX::ShakeNearby(this, Where, 2600.f, 0.25f);
			++Next;
		}
		break;
	case ERYHush::Calm:
	case ERYHush::Rest:
		if (Next < LeavingSteps && Age >= Next * StepEvery)
		{
			PlayStep(0.6f - 0.12f * Next, 0.85f - 0.15f * Next);
			++Next;
		}
		else if (Next >= LeavingSteps && Bright <= 0.f)
		{
			Destroy();
			return;
		}
		break;
	default:
		break;
	}

	Bright = FMath::Clamp(Bright + (bLit ? DeltaSeconds : -DeltaSeconds) / BeamFade, 0.f, 1.f);
	Beam->SetIntensity(BeamLumens * Bright * Bright);
	if (Bright > 0.f)
	{
		// he looks around: slowly while he listens, quickly after a noise; the hand that holds the lamp is never quite still
		Sweep += DeltaSeconds * (Phase == ERYHush::Knock ? 3.2f : 0.95f);
		const FRotator To = (At - Mouth).Rotation();
		const FVector Hand = URYTactileFX::Tremor(Age, 0.5f);
		Beam->SetWorldRotation(To + FRotator(4.f * FMath::Sin(Sweep * 0.63f) + Hand.Z, 15.f * FMath::Sin(Sweep) + Hand.Y, 0.f));
	}
}
