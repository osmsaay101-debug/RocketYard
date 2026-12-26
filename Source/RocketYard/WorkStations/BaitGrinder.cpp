#include "WorkStations/BaitGrinder.h"

#include "Components/AudioComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYEconomy.h"
#include "Core/RYMatchStats.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/OddityLocal.h"
#include "WorkStations/SeaCatch.h"

namespace BaitGrinder
{
	// Where the parts sit on SM_BaitGrinder (build_bait_grinder_g199.py), cm
	const FVector WheelAt(-34.0, 0.0, 62.0);
	const FVector RollerAt[2] = { FVector(0.0, -7.0, 84.0), FVector(0.0, 7.0, 84.0) };
	const FVector Mouth(0.0, 0.0, 110.0);
	const FVector Spout(0.0, 30.0, 52.5);
	constexpr float FallsIn = 0.32f;  // from his hands to the mouth
	constexpr float Swallowed = 1.35f; // nothing of it is seen after that
	constexpr double Reach = 330.0;
}

ABaitGrinder::ABaitGrinder()
{
	bReplicates = true;
	SetNetUpdateFrequency(5.f);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false; // only while it runs
	auto Part = [this](const TCHAR* Name, const TCHAR* Asset, const FVector& At)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		if (GrinderBody)
		{
			C->SetupAttachment(GrinderBody);
			C->SetRelativeLocation(At);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		if (Asset)
		{
			C->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Fishing/Station/%s.%s"), Asset, Asset)).Object);
		}
		return C;
	};
	GrinderBody = Part(TEXT("GrinderBody"), TEXT("SM_BaitGrinder"), FVector::ZeroVector);
	SetRootComponent(GrinderBody);
	GrinderBody->SetCollisionProfileName(TEXT("BlockAll"));
	GrinderWheel = Part(TEXT("GrinderWheel"), TEXT("SM_BaitGrinder_Wheel"), BaitGrinder::WheelAt);
	GrinderRollerA = Part(TEXT("GrinderRollerA"), TEXT("SM_BaitGrinder_Rollers"), BaitGrinder::RollerAt[0]);
	GrinderRollerB = Part(TEXT("GrinderRollerB"), TEXT("SM_BaitGrinder_Rollers"), BaitGrinder::RollerAt[1]);
	GrinderFish = Part(TEXT("GrinderFish"), nullptr, BaitGrinder::Mouth);
	GrinderFish->SetVisibility(false);

	USoundAttenuation* Near = ConstructorHelpers::FObjectFinder<USoundAttenuation>(TEXT("/Game/Audio/Environment/ATT_ToolHits.ATT_ToolHits")).Object;
	auto Loop = [this, Near](const TCHAR* Name, const TCHAR* Path)
	{
		UAudioComponent* C = CreateDefaultSubobject<UAudioComponent>(Name);
		C->SetupAttachment(GrinderBody);
		C->SetRelativeLocation(FVector(0.0, 0.0, 80.0));
		C->SetSound(ConstructorHelpers::FObjectFinder<USoundBase>(Path).Object);
		C->AttenuationSettings = Near;
		C->bAutoActivate = false;
		return C;
	};
	GrinderMotor = Loop(TEXT("GrinderMotor"), TEXT("/Game/Audio/Player/SFX_SoilVacuum_Motor_Loop.SFX_SoilVacuum_Motor_Loop"));
	GrinderTeeth = Loop(TEXT("GrinderTeeth"), TEXT("/Game/Audio/Player/SFX_SoilVacuum_Soil_Loop.SFX_SoilVacuum_Soil_Loop"));
	CoinSound = ConstructorHelpers::FObjectFinder<USoundBase>(TEXT("/Game/Audio/Club/SFX_Club_CoinJingle.SFX_Club_CoinJingle")).Object;
}

void ABaitGrinder::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ABaitGrinder, bBusy);
}

bool ABaitGrinder::Takes(const FInventoryItemData& Item)
{
	return Item.ItemId == FRYSeaCatch::SpoiledId;
}

FText ABaitGrinder::PromptFor(const FInventoryItemData& Item, const FString& Name) const
{
	if (!Takes(Item))
	{
		return INVTEXT("ÖĞÜTÜCÜ YALNIZ MUNDAR BALIK ALIR");
	}
	return bBusy ? INVTEXT("ÖĞÜTÜCÜ ÇALIŞIYOR") : RYUseKeys::Line(ERYUse::Take, TEXT("ÖĞÜTÜCÜYE AT: ") + Name);
}

FText ABaitGrinder::GetInteractPrompt_Implementation() const
{
	return bBusy ? INVTEXT("ÖĞÜTÜCÜ ÇALIŞIYOR") : INVTEXT("YEM ÖĞÜTÜCÜ: mundar balığı eline al, buraya at");
}

void ABaitGrinder::Interact_Implementation(AController* Interactor)
{
	// Nothing to do without a fish; one in his hands comes through ThrowIn (ACaveOddity::UseGoods)
}

bool ABaitGrinder::ThrowIn(ACaveOddity* Piece, ACH_Prisoner* Who)
{
	// Who: only with what is in his own hands, on his feet. How far: the server's own trace found the grinder, and he stands near it.
	// How often: one fish at a time, and a fish that went in is gone.
	if (!HasAuthority() || !IsValid(Piece) || !OddLocal::CanHold(Who) || ACaveOddity::CarriedBy(Who) != Piece
		|| FVector::Dist(Who->GetActorLocation(), GetActorLocation()) > BaitGrinder::Reach)
	{
		return false;
	}
	const FInventoryItemData Fish = Piece->GetGoods();
	if (!Takes(Fish))
	{
		OddLocal::Tell(Who, TEXT("Öğütücü yalnız mundar balık alır, buna yazık."), ENotifySeverity::Warning);
		return false;
	}
	if (bBusy || Piece->TakeGoods(1) <= 0) // can destroy the piece
	{
		return false;
	}
	bBusy = true;
	Payee = Who;
	GetWorldTimerManager().SetTimer(PayTimer, this, &ABaitGrinder::Pay, GrindSeconds, false);
	Multicast_Grind(Fish.Variant, Fish.WeightKg, Who->GetPawnViewLocation() + Who->GetActorForwardVector() * 45.0 - FVector(0.0, 0.0, 25.0));
	ForceNetUpdate();
	return true;
}

void ABaitGrinder::Pay()
{
	bBusy = false;
	ForceNetUpdate();
	ACH_Prisoner* Who = Payee.Get();
	Payee.Reset();
	if (UCOMP_PrisonerStash* Stash = IsValid(Who) ? Who->GetStashComponent() : nullptr)
	{
		const int32 Dollars = FRYEconomyRow::Get().RollGrinderPay();
		Stash->AddPersonalCoins(Dollars);
		RYStats::Add(Who, ERYStat::Earned, Dollars);
		OddLocal::Tell(Who, FString::Printf(TEXT("+$%d, mundar balık yem oldu."), Dollars), ENotifySeverity::Success);
	}
}

void ABaitGrinder::Multicast_Grind_Implementation(FName Kind, float Kg, FVector_NetQuantize From)
{
	if (URYTactileFX::ShowsCosmetics(this))
	{
		ShowGrind(Kind, Kg, From);
	}
}

void ABaitGrinder::ShowGrind(FName Kind, float Kg, const FVector& From)
{
	FInventoryItemData Fish;
	Fish.ItemId = FRYSeaCatch::SpoiledId;
	Fish.Variant = Kind;
	Fish.WeightKg = Kg;
	const FSeaCatchRow* Row = FRYSeaCatch::Of(Fish);
	GrinderFish->SetStaticMesh(Row ? (Row->OpenMesh ? Row->OpenMesh.Get() : Row->Mesh.Get()) : nullptr);
	GrinderFish->SetWorldScale3D(FVector(FRYSeaCatch::SizeOf(Fish)));
	GrinderFish->SetVisibility(true);
	FishFrom = From;
	Since = 0.f;
	NextMash = 0.55f;
	GrinderMotor->SetPitchMultiplier(0.6f);
	GrinderMotor->FadeIn(0.15f, 0.8f);
	SetActorTickEnabled(true);
}

void ABaitGrinder::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	using namespace BaitGrinder;
	const float Before = Since;
	Since += DeltaSeconds;
	auto Passes = [Before, this](float At) { return Before < At && Since >= At; };

	// The machine: up to speed at once, slower while the teeth have something between them, and it runs down slowly
	const bool bBites = Since > FallsIn && Since < Swallowed + 0.15f;
	const float Wanted = Since > GrindSeconds ? 0.f : bBites ? 0.7f + 0.12f * FMath::Sin(Since * 31.f) : 1.f;
	Speed = FMath::FInterpTo(Speed, Wanted, DeltaSeconds, Since > GrindSeconds ? 2.2f : 7.f);
	Turned = FMath::Fmod(Turned + Speed * 420.f * DeltaSeconds, 360.f);
	GrinderWheel->SetRelativeRotation(FRotator(0.f, 0.f, Turned));
	GrinderRollerA->SetRelativeRotation(FRotator(0.f, 0.f, Turned)); // their inner sides go down
	GrinderRollerB->SetRelativeRotation(FRotator(0.f, 0.f, -Turned));
	GrinderMotor->SetPitchMultiplier(0.35f + 0.4f * Speed);

	if (Passes(FallsIn))
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, GrinderFish->GetComponentLocation(), 0.6f, 1.3f);
		GrinderTeeth->SetPitchMultiplier(0.7f);
		GrinderTeeth->FadeIn(0.05f, 1.f);
	}
	if (Passes(Swallowed))
	{
		GrinderFish->SetVisibility(false);
		GrinderTeeth->FadeOut(0.3f, 0.f);
	}
	if (Passes(GrindSeconds))
	{
		GrinderMotor->FadeOut(1.2f, 0.f);
		UGameplayStatics::PlaySoundAtLocation(this, CoinSound, GetActorTransform().TransformPosition(Mouth), 0.6f, 1.1f, 0.f, GrinderMotor->AttenuationSettings);
	}
	if (GrinderFish->IsVisible() && GrinderFish->GetStaticMesh())
	{
		// Head first: in an arc to the mouth, then the rollers pull it down, shaking
		const FTransform Place = GetActorTransform();
		const FBox Box = GrinderFish->GetStaticMesh()->GetBoundingBox();
		const double Scale = GrinderFish->GetComponentScale().X, Long = Box.GetSize().X * Scale;
		const FQuat Down = Place.GetRotation() * FRotationMatrix::MakeFromXZ(FVector(0.0, 0.08, -1.0), FVector::RightVector).ToQuat();
		const float Fly = FMath::Clamp(Since / FallsIn, 0.f, 1.f), Sunk = FMath::Clamp((Since - FallsIn) / (Swallowed - FallsIn), 0.f, 1.f);
		const FVector Top = Place.TransformPosition(FVector(Mouth.X, Mouth.Y, RollerAt[0].Z + Long * 0.5 + 2.0));
		FVector At = FMath::Lerp(FishFrom, Top, static_cast<double>(Fly)) + FVector(0.0, 0.0, 34.0 * FMath::Sin(UE_PI * Fly));
		At.Z -= (Long + 4.0) * Sunk;
		const double Shakes = bBites ? 1.0 : 0.0;
		At += Place.GetRotation().RotateVector(FVector(FMath::Sin(Since * 74.f), FMath::Sin(Since * 61.f), 0.0)) * 0.8 * Shakes;
		const FQuat Turn = FQuat::Slerp(Place.GetRotation() * FRotationMatrix::MakeFromXZ(FVector::ForwardVector, FVector::UpVector).ToQuat(), Down, FMath::SmoothStep(0.f, 1.f, Fly))
			* FQuat(FVector::ForwardVector, 0.10 * Shakes * FMath::Sin(Since * 47.f));
		GrinderFish->SetWorldLocationAndRotation(At - Turn.RotateVector(Box.GetCenter() * Scale), Turn);
	}
	while (Since >= NextMash && NextMash < GrindSeconds - 0.1f)
	{
		// Out of the spout it comes in lumps, and some of it out of the top
		NextMash += 0.11f;
		FRYBurstParams Lumps = FRYBurstParams::Chips(FLinearColor(0.30f, 0.07f, 0.055f), 4);
		Lumps.bSpheres = true;
		Lumps.SizeCm = 2.2f;
		Lumps.Speed = 70.f;
		Lumps.ConeDegrees = 22.f;
		Lumps.Life = 0.4f;
		const FTransform Place = GetActorTransform();
		URYTactileFX::Burst(this, Place.TransformPosition(Spout), Place.TransformVectorNoScale(FVector(0.0, 0.8, -0.6)), Lumps);
		if (Since < Swallowed)
		{
			FRYBurstParams Drops = FRYBurstParams::Splash(3);
			Drops.Color = FLinearColor(0.35f, 0.05f, 0.045f);
			Drops.SizeCm = 0.9f;
			Drops.Speed = 130.f;
			URYTactileFX::Burst(this, Place.TransformPosition(Mouth - FVector(0.0, 0.0, 8.0)), FVector::UpVector, Drops);
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Place.TransformPosition(Mouth), 0.22f, FMath::FRandRange(0.7f, 1.1f));
		}
	}
	if (Since > GrindSeconds && Speed < 0.01f)
	{
		Speed = 0.f;
		SetActorTickEnabled(false);
	}
}
