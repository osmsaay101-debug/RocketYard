#include "Player/COMP_Sickle.h"
#include "Animation/AnimSequence.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/RYImpactCameraShake.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/FarmCropPlot.h"

namespace
{
	/** From here on the swing can be left: the server and the others hear of it before the next one would begin */
	constexpr float LetGoAt = 0.5f;
	constexpr float WhooshAt = 0.13f;

	/** The own view's swing. The blade points Yaw degrees to the right of straight ahead and Lift degrees up; its edge always
	 *  leads to the left. Move: the fist, from where it rests (camera space, cm at the view's scale) */
	struct FSwingKey
	{
		float Time, Yaw, Lift, Bank;
		FVector Move;
	};
	const FSwingKey SwingKeys[] = {
		{ 0.00f,  20.f,  68.f,   0.f, FVector(0.0, 0.0, 0.0) },
		{ 0.14f,  58.f,  44.f,  10.f, FVector(-5.0, 6.0, 4.0) },    // drawn back to the right
		{ 0.30f,   4.f,  14.f,   0.f, FVector(8.0, -8.0, 1.5) },    // before him: it meets the corn. Its face stays turned up to his eyes
		{ 0.42f, -46.f,  16.f,  -6.f, FVector(2.0, -23.0, 0.5) },
		{ 0.54f, -66.f,  24.f, -12.f, FVector(-5.0, -27.0, 2.0) },  // swung out to the left
		{ 0.68f, -14.f,  58.f,  -7.f, FVector(-2.0, -9.0, 3.5) },   // back, the blade up
		{ 0.80f,  20.f,  68.f,   0.f, FVector(0.0, 0.0, 0.0) },
	};
	constexpr int32 NumKeys = UE_ARRAY_COUNT(SwingKeys);

	/** Smooth through every key, still at both ends */
	template <typename T, typename F>
	T AtTime(float Time, F Get)
	{
		int32 i = 0;
		while (i < NumKeys - 2 && Time >= SwingKeys[i + 1].Time)
		{
			++i;
		}
		auto Slope = [&](int32 k) -> T
		{
			return k <= 0 || k >= NumKeys - 1 ? T(Get(0) - Get(0)) : T((Get(k + 1) - Get(k - 1)) / (SwingKeys[k + 1].Time - SwingKeys[k - 1].Time));
		};
		const float Span = SwingKeys[i + 1].Time - SwingKeys[i].Time;
		const float u = FMath::Clamp((Time - SwingKeys[i].Time) / Span, 0.f, 1.f);
		return FMath::CubicInterp(T(Get(i)), T(Slope(i) * Span), T(Get(i + 1)), T(Slope(i + 1) * Span), u);
	}

	FQuat BladeTurn(float Yaw, float Lift, float Bank)
	{
		const FVector Blade = FRotator(Lift, Yaw, 0.f).Vector();
		const FVector Edge = FRotator(0.f, Yaw - 90.f, 0.f).Vector();
		return FQuat(Blade, FMath::DegreesToRadians(Bank)) * FRotationMatrix::MakeFromZX(Blade, Edge).ToQuat();
	}
}

UCOMP_Sickle::UCOMP_Sickle()
{
	WarmUp = MeetsAt;
	RunDown = 0.3f;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> BodyFinder(TEXT("/Game/Art/Tools/Sickle/SM_Tool_Sickle.SM_Tool_Sickle"));
	BodyMesh = BodyFinder.Object;
	static ConstructorHelpers::FObjectFinder<UAnimSequence> SwingFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Sickle_Swing.Anim_Prisoner_V3_Sickle_Swing"));
	static ConstructorHelpers::FObjectFinder<UAnimSequence> SwingBFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Sickle_Swing_B.Anim_Prisoner_V3_Sickle_Swing_B"));
	SwingClips[0] = SwingFinder.Object;
	SwingClips[1] = SwingBFinder.Object;
	static ConstructorHelpers::FObjectFinder<USoundBase> Whoosh1(TEXT("/Game/Audio/Player/SW_Sickle_Swing_1.SW_Sickle_Swing_1"));
	static ConstructorHelpers::FObjectFinder<USoundBase> Whoosh2(TEXT("/Game/Audio/Player/SW_Sickle_Swing_2.SW_Sickle_Swing_2"));
	static ConstructorHelpers::FObjectFinder<USoundBase> Whoosh3(TEXT("/Game/Audio/Player/SW_Sickle_Swing_3.SW_Sickle_Swing_3"));
	SwingSounds = { Whoosh1.Object, Whoosh2.Object, Whoosh3.Object };
}

bool UCOMP_Sickle::IsOwned() const
{
	const UCOMP_PrisonerStash* Stash = Prisoner()->GetStashComponent();
	return Stash && Stash->HasSickle();
}

bool UCOMP_Sickle::MayCarry(const AActor& Thing) const
{
	return ACaveOddity::OnBackOf(Prisoner()) == &Thing;
}

void UCOMP_Sickle::SetHeld(bool bHeld)
{
	bLetGo = !bHeld && IsOn() && Swing >= 0.f && Swing < LetGoAt && MayRun();
	if (!bLetGo)
	{
		Super::SetHeld(bHeld);
	}
}

// =====================================================================================================================
// Server
// =====================================================================================================================

void UCOMP_Sickle::Work(double Now)
{
	// Who and how often: UCOMP_PowerTool. How far: CutCorn measures from where he stands on the server.
	NextStep = Now + SwingSeconds / FMath::Max(0.1f, Prisoner()->GetToolsComponent()->GetSwingPace());
	Reap();
}

int32 UCOMP_Sickle::Reap()
{
	ACH_Prisoner* Me = Prisoner();
	ADenseCornfieldManager* Field = ADenseCornfieldManager::Find(GetWorld());
	if (!Field)
	{
		return 0;
	}
	int32 Ripe = 0;
	FVector Middle;
	const int32 Fell = Field->CutCorn(Me, Reach, HalfAngle, Ripe, Middle);
	const int32 Cobs = FMath::Max(0, Fell - Ripe) * CobsPerCorn + Ripe * CobsPerRipe;
	if (Cobs <= 0)
	{
		return 0;
	}

	ACaveOddity* Basket = ACaveOddity::OnBackOf(Me);
	const int32 Had = Basket ? Basket->GetCorn() : 0;
	const int32 Gave = ACornStalkHarvestActor::GiveCorn(Me, Cobs, 1, Middle);
	const int32 Into = Basket ? Basket->GetCorn() - Had : 0;
	if (Into > 0)
	{
		Field->Multicast_CobsFly(Me, Middle, static_cast<uint8>(FMath::Min(Into, 12)));
	}
	if (Into < Gave && GetWorld()->IsGameWorld())
	{
		Tell(Basket ? TEXT("Sepet doldu! Misirlar yere dusuyor.") : TEXT("Misirlar yere dusuyor. Sepeti al: orak elindeyken sirtinda durur."), GetWorld()->GetTimeSeconds());
	}
	if (GetWorld()->IsGameWorld())
	{
		AFarmMole::TryAmbushPrisoner(GetWorld(), Me, MoleChance);
	}
	return Gave;
}

// =====================================================================================================================
// Looks and sound, on every machine for itself
// =====================================================================================================================

void UCOMP_Sickle::BeginSwing(float Already)
{
	Swing = Already;
	bBit = false;
	UAnimSequence* Clip = SwingClips[SwingCount++ % 2];
	Prisoner()->PlayOneShot(Clip ? Clip : SwingClips[0].Get(), Prisoner()->GetToolsComponent()->GetSwingPace());
}

void UCOMP_Sickle::Meet()
{
	const ACH_Prisoner* Me = Prisoner();
	const ADenseCornfieldManager* Field = ADenseCornfieldManager::Find(GetWorld());
	bBit = Field && Field->IsCornAhead(Me, Reach, HalfAngle);
	const APlayerController* PC = bBit && Me->IsLocallyControlled() ? Cast<APlayerController>(Me->GetController()) : nullptr;
	if (PC && PC->PlayerCameraManager)
	{
		PC->PlayerCameraManager->StartCameraShake(URYImpactCameraShake::StaticClass(), 0.10f);
	}
}

void UCOMP_Sickle::UpdateFeel(float DeltaSeconds)
{
	Super::UpdateFeel(DeltaSeconds);
	ACH_Prisoner* Me = Prisoner();
	if (Me->GetEquippedToolSlot() != ToolSlot || Me->IsTased())
	{
		Swing = -1.f;
		if (bLetGo) // he put it away in the middle of the last swing
		{
			bLetGo = false;
			Super::SetHeld(false);
		}
		return;
	}
	if (Swing < 0.f)
	{
		if (!IsOn())
		{
			return;
		}
		BeginSwing(0.f);
	}
	const float Before = Swing;
	Swing += DeltaSeconds * Me->GetToolsComponent()->GetSwingPace();
	if (Before < WhooshAt && Swing >= WhooshAt && GetWorld()->IsGameWorld() && SwingSounds.Num() > 0)
	{
		if (USoundBase* Sound = SwingSounds[FMath::RandRange(0, SwingSounds.Num() - 1)])
		{
			UGameplayStatics::SpawnSoundAttached(Sound, Me->EquippedToolMesh, NAME_None, FVector::ZeroVector, EAttachLocation::KeepRelativeOffset, true, 0.5f, FMath::FRandRange(0.94f, 1.06f), 0.f, Hearing);
		}
	}
	if (Before < MeetsAt && Swing >= MeetsAt)
	{
		Meet();
	}
	if (bLetGo && Swing >= LetGoAt)
	{
		bLetGo = false;
		Super::SetHeld(false);
	}
	if (Swing >= SwingSeconds)
	{
		if (IsOn())
		{
			BeginSwing(FMath::Min(Swing - SwingSeconds, 0.1f));
		}
		else
		{
			Swing = -1.f;
		}
	}
}

float UCOMP_Sickle::ShownTime() const
{
	// It all but stands still where it bites, and catches up
	return bBit ? Swing - 0.03f * FMath::Exp(-FMath::Square((Swing - MeetsAt - 0.045f) / 0.03f)) : Swing;
}

FRotator UCOMP_Sickle::RestingPose()
{
	return BladeTurn(SwingKeys[0].Yaw, SwingKeys[0].Lift, SwingKeys[0].Bank).Rotator();
}

FTransform UCOMP_Sickle::GetViewPose(const FVector& Loc, const FRotator& Rot, float Scale) const
{
	if (Swing < 0.f)
	{
		return Super::GetViewPose(Loc, Rot, Scale);
	}
	const float Time = ShownTime();
	const float Yaw = AtTime<float>(Time, [](int32 k) { return SwingKeys[k].Yaw; });
	const float Lift = AtTime<float>(Time, [](int32 k) { return SwingKeys[k].Lift; });
	const float Bank = AtTime<float>(Time, [](int32 k) { return SwingKeys[k].Bank; });
	const FVector Move = AtTime<FVector>(Time, [](int32 k) { return SwingKeys[k].Move; });
	return Super::GetViewPose(Loc + Move, BladeTurn(Yaw, Lift, Bank).Rotator(), Scale);
}

FVector UCOMP_Sickle::GetLeftHandSway() const
{
	if (Swing < 0.f)
	{
		return FVector::ZeroVector;
	}
	// Out of the blade's way while it comes, then it sweeps the falling stalks aside
	const float Away = FMath::Square(FMath::Sin(UE_PI * FMath::Clamp((Swing - 0.10f) / 0.62f, 0.f, 1.f)));
	return FVector(-3.0, -9.0, 5.0) * Away;
}

void UCOMP_Sickle::Debug_Own()
{
	Prisoner()->GetStashComponent()->bHasSickle = true;
}

FString UCOMP_Sickle::Debug_Say() const
{
	return FString::Printf(TEXT("swing %.2f bit %d"), Swing, bBit);
}

FString UCOMP_Sickle::Debug_Mow(int32 Cobs, float WalkSpeed)
{
	ACH_Prisoner* Me = Prisoner();
	ADenseCornfieldManager* Field = GetWorld() ? ADenseCornfieldManager::Find(GetWorld()) : nullptr;
	if (!Me || !Field || GetWorld()->IsGameWorld())
	{
		return FString();
	}
	Me->GetToolsComponent()->Debug_Equip(ToolSlot);
	const FVector Middle = Field->GetActorLocation();
	const double Lane = 1.7 * Reach;
	const double Ends = Field->HalfExtentY - 60.0;
	FVector At(Middle.X - Field->HalfExtentX + 0.5 * Lane, Middle.Y - Ends, Middle.Z);
	double Way = 1.0, Seconds = MeetsAt, Cost = 0.0, Worst = 0.0;
	int32 Got = 0, Swings = 0, Empty = 0, Several = 0;
	while (Got < Cobs && Swings < 400)
	{
		float Ground = static_cast<float>(At.Z);
		Field->SampleGroundZ(static_cast<float>(At.X), static_cast<float>(At.Y), Ground);
		Me->SetActorLocationAndRotation(FVector(At.X, At.Y, Ground + 95.0), FRotator(0.f, 90.f * Way, 0.f));
		const double Start = FPlatformTime::Seconds();
		const int32 Now = Reap();
		const double Took = FPlatformTime::Seconds() - Start;
		Cost += Took;
		Worst = FMath::Max(Worst, Took);
		Got += Now;
		if (Got > 0) // the clock starts at the first corn
		{
			++Swings;
			Empty += Now == 0;
			Several += Now > 1;
			Seconds += SwingSeconds;
		}
		At.Y += Way * WalkSpeed * SwingSeconds;
		if (FMath::Abs(At.Y - Middle.Y) > Ends)
		{
			At.Y = Middle.Y + Way * Ends;
			Way = -Way;
			At.X += Lane;
			Seconds += Got > 0 ? Lane / WalkSpeed : 0.0;
		}
	}
	return FString::Printf(TEXT("sickle: %d cobs in %.1f s, %d swings, %d of them with more than one cob, %d with none; %.2f ms a swing, worst %.2f"), Got, Seconds - SwingSeconds, Swings, Several, Empty, 1000.0 * Cost / FMath::Max(1, Swings), 1000.0 * Worst);
}
