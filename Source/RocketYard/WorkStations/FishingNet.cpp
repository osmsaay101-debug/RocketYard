#include "WorkStations/FishingNet.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Environment/SeaWaterVolume.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_FishingNet.h"
#include "Player/COMP_PrisonerWatch.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/RYWorkCoopSubsystem.h"

namespace
{
	constexpr float FarthestThrow = 3000.f;  // the rope is no longer than the fishing line
	constexpr float LandedFor = 1.1f;        // it lies there before it is back in his hand
	constexpr float SpilledFor = 0.55f;
	constexpr float LongestSoak = 90.f;
}

AFishingNet::AFishingNet()
{
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetUpdateFrequency(30.f);
	PrimaryActorTick.bCanEverTick = true;

	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	auto Part = [this](const TCHAR* Name, const TCHAR* Path)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(RootComponent);
		C->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(Path).Object);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetVisibility(false);
		return C;
	};
	OpenMesh = Part(TEXT("OpenMesh"), TEXT("/Game/Art/Tools/Net/SM_Net_Open.SM_Net_Open"));
	FullMesh = Part(TEXT("FullMesh"), TEXT("/Game/Art/Tools/Net/SM_Net_Full.SM_Net_Full"));

	static ConstructorHelpers::FObjectFinder<UDataTable> TableFinder(TEXT("/Game/Data/DT_FishingNet.DT_FishingNet"));
	Table = TableFinder.Object;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Mackerel(TEXT("/Game/Art/Fishing/SM_Fish_Mackerel.SM_Fish_Mackerel"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Snapper(TEXT("/Game/Art/Fishing/SM_Fish_Snapper.SM_Fish_Snapper"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Boot(TEXT("/Game/Art/Fishing/SM_Catch_YellowBoot.SM_Catch_YellowBoot"));
	CatchMeshes = { Mackerel.Object, Snapper.Object, Boot.Object };
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Rope(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	RopeMesh = Rope.Object;
	static ConstructorHelpers::FObjectFinder<USoundBase> Splash(TEXT("/Game/Audio/Environment/SC_Fish_Splash.SC_Fish_Splash"));
	SplashSound = Splash.Object;
	static ConstructorHelpers::FObjectFinder<USoundBase> Spill(TEXT("/Game/Audio/Environment/SFX_Fish_Catch.SFX_Fish_Catch"));
	SpillSound = Spill.Object;
}

void AFishingNet::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AFishingNet, Thrower);
	DOREPLIFETIME(AFishingNet, Phase);
	DOREPLIFETIME(AFishingNet, Caught);
	DOREPLIFETIME(AFishingNet, Progress);
}

const FFishingNetRow& AFishingNet::Settings()
{
	static const FFishingNetRow Plain;
	const UDataTable* From = GetDefault<AFishingNet>()->Table;
	const FFishingNetRow* Row = From ? From->FindRow<FFishingNetRow>(TEXT("Default"), TEXT("FishingNet"), false) : nullptr;
	return Row ? *Row : Plain;
}

void AFishingNet::BeginPlay()
{
	Super::BeginPlay();
	const FFishingNetRow& Set = Settings();
	Shoal = FMath::RandRange(FMath::Max(1, Set.FishMin), FMath::Clamp(Set.FishMax, FMath::Max(1, Set.FishMin), 12));
}

void AFishingNet::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	// However it goes, he has his net back
	if (HasAuthority() && IsValid(Thrower) && EndPlayReason == EEndPlayReason::Destroyed)
	{
		ServerTellLost();
		Thrower->GetFishingNet()->ServerNetBack(this);
	}
	Super::EndPlay(EndPlayReason);
}

void AFishingNet::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (HasAuthority())
	{
		// The rope is in his hand, or it is nobody's
		if (!IsValid(Thrower) || !Thrower->GetController() || Thrower->IsTased() || Thrower->GetEquippedToolSlot() != UCOMP_FishingNet::ToolSlot
			|| FVector::DistSquared(Thrower->GetActorLocation(), GetActorLocation()) > FMath::Square(FarthestThrow))
		{
			Destroy();
			return;
		}
		PhaseTime += DeltaTime;
		switch (Phase)
		{
		case EFishingNetPhase::Flying:  ServerFly(DeltaTime); break;
		case EFishingNetPhase::Soaking: ServerSoak(DeltaTime); break;
		case EFishingNetPhase::Hauled:  ServerHaul(DeltaTime); break;
		default:
			if (PhaseTime >= (Phase == EFishingNetPhase::Missed ? LandedFor : SpilledFor))
			{
				Destroy();
				return;
			}
		}
	}
	if (URYTactileFX::ShowsCosmetics(this))
	{
		Draw(DeltaTime);
	}
}

// =====================================================================================================================
// Server
// =====================================================================================================================

void AFishingNet::ServerTellLost()
{
	// G-158: a net that comes back before it was hauled in says why (knocked down, another tool in the hand, too far away)
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Thrower->GetController());
	if (!PC || Phase == EFishingNetPhase::Missed || Phase == EFishingNetPhase::Spilled)
	{
		return;
	}
	const bool bTased = Thrower->IsTased();
	const bool bTooFar = FVector::DistSquared(Thrower->GetActorLocation(), GetActorLocation()) > FMath::Square(FarthestThrow);
	FString Why = bTased ? TEXT("Ağın ipi elinden kaydı!") : bTooFar ? TEXT("Çok uzaklaştın, ağın ipi koptu!") : TEXT("Ağın ipini bıraktın!");
	if (Caught.Num() > 0)
	{
		Why += FString::Printf(TEXT(" İçindeki %d av kaçtı."), Caught.Num());
	}
	PC->Client_ShowStatusMessage(FText::FromString(Why), ENotifySeverity::Warning);
	if (!bTased && (bTooFar || Caught.Num() > 0))
	{
		UCOMP_PrisonerWatch::MakeNoise(this, Thrower, Thrower->GetActorLocation(), ERYNoise::LineSnap);
	}
}

void AFishingNet::Throw(ACH_Prisoner* By, const FVector& InVelocity)
{
	Thrower = By;
	Velocity = InVelocity;
	SetPhase(EFishingNetPhase::Flying);
}

void AFishingNet::SetPhase(EFishingNetPhase New)
{
	Phase = New;
	PhaseTime = 0.f;
	ForceNetUpdate();
}

bool AFishingNet::IsPulled() const
{
	return Thrower->GetFishingNet()->IsOn();
}

void AFishingNet::ServerFly(float Dt)
{
	const FVector From = GetActorLocation();
	Velocity.Z -= 980.0 * Dt;
	const FVector To = From + Velocity * Dt;

	// Only real sea water: the mine and the caves below the sea are dry (as for the fishing line)
	float Surface = 0.f;
	if (USeaWaterLibrary::GetWaterSurfaceAt(this, To, Surface) && To.Z <= Surface && From.Z >= Surface - 60.f)
	{
		WaterZ = Surface;
		FellAt = FVector(To.X, To.Y, Surface);
		SetActorLocation(FellAt);
		NextFish = Settings().FirstAfter * FMath::FRandRange(0.67f, 1.33f);
		SetPhase(EFishingNetPhase::Soaking);
		return;
	}
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ThrowNet), false, this);
	Params.AddIgnoredActor(Thrower);
	if (GetWorld()->LineTraceSingleByChannel(Hit, From, To, ECC_Visibility, Params))
	{
		SetActorLocation(Hit.ImpactPoint + FVector(0.0, 0.0, 12.0));
		SetPhase(EFishingNetPhase::Missed);
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Thrower->GetController()))
		{
			PC->Client_ShowStatusMessage(INVTEXT("Ağ karaya düştü! Denize doğru at."), ENotifySeverity::Warning);
		}
		return;
	}
	SetActorLocation(To);
}

void AFishingNet::ServerSoak(float Dt)
{
	const FFishingNetRow& Set = Settings();
	if (Caught.Num() < Shoal && PhaseTime >= NextFish)
	{
		NextFish = PhaseTime + Set.Every * FMath::FRandRange(0.67f, 1.33f);
		Caught.Add(FMath::FRand() < Set.BootShare ? ESeaCatchType::YellowBoot : FMath::FRand() < 0.57f ? ESeaCatchType::Mackerel : ESeaCatchType::Snapper);
		ForceNetUpdate();
	}
	if (IsPulled() || PhaseTime > LongestSoak)
	{
		SetPhase(EFishingNetPhase::Hauled);
	}
}

void AFishingNet::ServerHaul(float Dt)
{
	if (IsPulled())
	{
		const FFishingNetRow& Set = Settings();
		Progress = FMath::Min(1.f, Progress + Dt / FMath::Max(0.5f, Set.HaulSeconds + Set.HaulSecondsPerFish * Caught.Num()));
	}
	// Along the water to him, and the last bit up on the rope. Over a beach or a pier it comes on top of the ground
	const FVector Feet = Thrower->GetActorLocation();
	const FVector Ahead = (FellAt - Feet).GetSafeNormal2D();
	const FVector End = Feet + Ahead * 95.0;
	FVector At = FMath::Lerp(FellAt, FVector(End.X, End.Y, WaterZ), FMath::Min(1.f, Progress / 0.94f));
	const float Lift = FMath::SmoothStep(LiftFrom, 1.f, Progress);
	At.Z = FMath::Lerp(WaterZ + 6.0, FMath::Max(Feet.Z + 40.0, WaterZ + 6.0), Lift);
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ThrowNet), false, this);
	Params.AddIgnoredActor(Thrower);
	if (GetWorld()->LineTraceSingleByChannel(Hit, FVector(At.X, At.Y, FMath::Max(Feet.Z, WaterZ) + 90.0), FVector(At.X, At.Y, WaterZ - 60.0), ECC_Visibility, Params))
	{
		At.Z = FMath::Max(At.Z, Hit.ImpactPoint.Z + 38.0);
	}
	At.Z = FMath::FInterpTo(GetActorLocation().Z, At.Z, Dt, 9.f); // no jump at an edge
	SetActorLocationAndRotation(At, FRotator(0.f, (-Ahead).Rotation().Yaw, 0.f));

	if (Progress >= 1.f)
	{
		ServerSpill();
	}
}

void AFishingNet::ServerSpill()
{
	int32 Fish = 0, Boots = 0, Place = 0;
	auto LayFish = [&](ESeaCatchType Type)
	{
		if (ACaveOddity::GiveToBaskets(Thrower, ACaughtSeaActor::FishItem(Type)) > 0)
		{
			++Fish; // G-118: into the basket that stands beside him
			return;
		}
		// One beside the other on dry ground; they lie still already, nobody has to slap them
		const FVector Spot = ACaughtSeaActor::ShoreSpot(*Thrower, Place++, this) + FVector(0.0, 0.0, 14.0 + 3.0 * (Place % 3));
		const FRotator Facing(0.f, FMath::FRandRange(-180.f, 180.f), 0.f);
		Fish += ACaveOddity::PopGoods(GetWorld(), ACaughtSeaActor::FishItem(Type), Spot, FVector::ZeroVector, &Facing) ? 1 : 0;
	};
	for (const ESeaCatchType Type : Caught)
	{
		if (Type == ESeaCatchType::YellowBoot)
		{
			FActorSpawnParameters Params;
			Params.Owner = Thrower;
			Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			if (ACaughtSeaActor* Boot = GetWorld()->SpawnActor<ACaughtSeaActor>(ACaughtSeaActor::StaticClass(), GetActorLocation(), FRotator::ZeroRotator, Params))
			{
				Boot->InitCatch(Type, GetActorLocation(), ACaughtSeaActor::ShoreSpot(*Thrower, Place++, this), FellAt, WaterZ, Thrower);
			}
			++Boots;
		}
		else
		{
			LayFish(Type);
		}
	}
	// F5-06: as with the rod, somebody fishing beside him brings one more
	AController* Partner = nullptr;
	const bool bCoop = Fish > 0 && URYWorkCoopSubsystem::NoteAndCheck(this, Thrower->GetController(), EWorkJobType::Fishing, Thrower->GetActorLocation(),
		URYWorkCoopSubsystem::CoopRadius(EWorkJobType::Fishing), URYWorkCoopSubsystem::CoopWindow(EWorkJobType::Fishing), &Partner);
	if (bCoop)
	{
		LayFish(ESeaCatchType::Mackerel);
	}
	LastSpilled = Fish;
	if (Fish > 0)
	{
		UCOMP_PrisonerWatch::HonestWork(Thrower, static_cast<float>(Fish));
	}
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Thrower->GetController()))
	{
		PC->Client_ShowStatusMessage(LastSpilled + Boots > 0
			? FText::FromString(FString::Printf(TEXT("Ağdan %d balık çıktı!"), LastSpilled) + (Boots > 0 ? FString::Printf(TEXT(" (%d çizme)"), Boots) : FString())
				+ (bCoop ? URYWorkCoopSubsystem::CoopSuffix(1, Partner) : FString()))
			: INVTEXT("Ağ boş çıktı! Biraz daha bekle."), LastSpilled > 0 ? ENotifySeverity::Success : ENotifySeverity::Warning);
	}
	SetPhase(EFishingNetPhase::Spilled);
}

// =====================================================================================================================
// Looks, on every machine for itself
// =====================================================================================================================

int32 AFishingNet::GetShownFish() const
{
	int32 Shown = 0;
	for (const UStaticMeshComponent* Fish : FishMeshes)
	{
		Shown += Fish && Fish->IsVisible() ? 1 : 0;
	}
	return Shown;
}

bool AFishingNet::IsShownFull() const
{
	return FullMesh->IsVisible();
}

void AFishingNet::SplashRound(float Radius, int32 Points, int32 Drops) const
{
	for (int32 i = 0; i < Points; ++i)
	{
		const FVector Out = FRotator(0.f, 360.f * i / Points + 17.f, 0.f).Vector();
		URYTactileFX::Burst(this, GetActorLocation() + Out * Radius + FVector(0.0, 0.0, 3.0), (FVector::UpVector * 1.4 + Out).GetSafeNormal(), FRYBurstParams::Splash(Drops));
	}
}

void AFishingNet::PlayChanges()
{
	const FVector At = GetActorLocation();
	if (Phase != DrawnPhase)
	{
		DrawnPhase = Phase;
		DrawnPhaseTime = 0.f;
		if (Phase == EFishingNetPhase::Soaking)
		{
			SplashRound(OpenRadius * 0.92f, 9, 6); // the lead line hits the water all round
			URYTactileFX::Sound(this, SplashSound, ERYProcSfx::Splash, At, 1.f, 0.8f);
		}
		else if (Phase == EFishingNetPhase::Missed)
		{
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, At, 0.6f, 1.2f);
		}
		else if (Phase == EFishingNetPhase::Spilled)
		{
			SplashRound(30.f, 5, 7);
			URYTactileFX::Sound(this, SpillSound, ERYProcSfx::Splash, At, 1.f, 0.9f);
		}
	}
	if (Caught.Num() > DrawnFish)
	{
		DrawnFish = Caught.Num();
		Twitch = 1.f;
		const FVector Where = At + FRotator(0.f, DrawnFish * 137.f, 0.f).Vector() * OpenRadius * 0.45;
		URYTactileFX::Burst(this, Where + FVector(0.0, 0.0, 3.0), FVector::UpVector, FRYBurstParams::Splash(9));
		URYTactileFX::Sound(this, SplashSound, ERYProcSfx::Splash, Where, 0.6f, FMath::FRandRange(1.1f, 1.3f));
	}
}

void AFishingNet::Draw(float Dt)
{
	Clock += Dt;
	DrawnPhaseTime += Dt;
	Twitch = FMath::Max(0.f, Twitch - Dt * 1.8f);
	PlayChanges();

	const bool bHauled = Phase == EFishingNetPhase::Hauled;
	const bool bSpilled = Phase == EFishingNetPhase::Spilled;
	const float Close = bHauled ? FMath::Clamp(Progress / CloseBy, 0.f, 1.f) : 0.f;
	const float Lift = bHauled ? FMath::SmoothStep(LiftFrom - 0.08f, LiftFrom + 0.1f, Progress) : bSpilled ? 1.f : 0.f;
	const bool bFull = Close >= 1.f || bSpilled;
	const float Pull = Thrower && Thrower->GetFishingNet() && Thrower->GetFishingNet()->IsOn() ? 1.f : 0.f;

	// ---- the spread net: opens as it flies, lies on the water, is drawn together
	OpenMesh->SetVisibility(!bFull);
	if (!bFull)
	{
		const float Opened = Phase == EFishingNetPhase::Flying ? FMath::InterpEaseOut(0.f, 1.f, FMath::Clamp(DrawnPhaseTime / 0.6f, 0.f, 1.f), 1.8f) : 1.f;
		const float Wide = Phase == EFishingNetPhase::Flying ? FMath::Lerp(0.14f, 1.f, Opened) : FMath::Lerp(1.f, 0.2f, FMath::SmoothStep(0.f, 1.f, Close));
		// The sea is not clear: on it the net must lie flat, a hand deeper nobody sees it any more
		constexpr float Flat = 0.09f;
		const float Laid = Phase == EFishingNetPhase::Soaking ? FMath::SmoothStep(0.f, 0.7f, DrawnPhaseTime) : 1.f;
		const float Tall = Phase == EFishingNetPhase::Flying ? FMath::Lerp(2.4f, 0.85f, Opened) : FMath::Lerp(FMath::Lerp(0.85f, Flat, Laid), 1.9f, Close);
		FVector At(0.0, 0.0, 0.0);
		FRotator Turn(0.f, DrawnPhaseTime * 170.f, 0.f);
		if (Phase == EFishingNetPhase::Flying)
		{
			Turn.Pitch = 10.f * FMath::Sin(DrawnPhaseTime * 5.f); // it flutters round its middle
			Turn.Roll = 8.f * FMath::Cos(DrawnPhaseTime * 6.f);
		}
		else if (Phase == EFishingNetPhase::Missed)
		{
			Turn = FRotator::ZeroRotator;
			At.Z = 4.0;
		}
		else
		{
			// Floats on the waves; every fish tugs at it
			Turn.Yaw = 102.f;
			At.Z = 7.0 + 1.2 * FMath::Sin(Clock * 2.4f) - 5.0 * Twitch * FMath::Abs(FMath::Sin(Clock * 21.f));
			Turn.Pitch = 0.8f * FMath::Sin(Clock * 1.7f) + 1.5f * Twitch * FMath::Sin(Clock * 26.f);
			Turn.Roll = 0.7f * FMath::Cos(Clock * 2.1f);
		}
		const float Ripple = 1.f + 0.03f * FMath::Sin(Clock * 3.1f);
		OpenMesh->SetRelativeTransform(FTransform(Turn, At, FVector(Wide * Ripple, Wide / Ripple, Tall)));
	}

	// ---- drawn together: trails behind the rope in the water, hangs from it out of the water, sinks down when it is emptied
	FullMesh->SetVisibility(bFull && (!bSpilled || DrawnPhaseTime < 0.4f));
	const float Fill = FMath::Clamp(0.62f + 0.055f * Caught.Num(), 0.62f, 1.f);
	FTransform Bag;
	if (bFull)
	{
		const float Thrash = FMath::Min(1.f, Caught.Num() / 4.f) * (bSpilled ? 0.f : 1.f);
		const FVector Shake(1.6 * Thrash * FMath::Sin(Clock * 19.f), 1.8 * Thrash * FMath::Sin(Clock * 23.f + 1.f), 0.0);
		// The actor looks to the thrower: pitched back the sack lies behind its rope
		const FRotator Lies(FMath::Lerp(-66.f, 0.f, Lift) + 5.f * FMath::Sin(Clock * 3.3f), 0.f, (4.f + 5.f * Lift) * FMath::Sin(Clock * 2.6f) + 3.f * Thrash * FMath::Sin(Clock * 17.f));
		const float Sag = bSpilled ? FMath::Clamp(1.f - DrawnPhaseTime / 0.4f, 0.12f, 1.f) : 1.f;
		const float Beat = 1.f + 0.035f * Thrash * FMath::Sin(Clock * 14.f);
		Bag = FTransform(Lies, Shake - FVector(0.0, 0.0, bSpilled ? 60.0 * (1.0 - Sag) : 0.0), FVector(Fill * Beat, Fill / Beat, Fill * Sag));
		FullMesh->SetRelativeTransform(Bag);
	}

	// ---- the catch
	while (FishMeshes.Num() < Caught.Num())
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(false);
		C->SetupAttachment(RootComponent);
		C->RegisterComponent();
		FishMeshes.Add(C);
	}
	for (int32 i = 0; i < FishMeshes.Num(); ++i)
	{
		UStaticMeshComponent* C = FishMeshes[i];
		const bool bIn = Caught.IsValidIndex(i) && !bSpilled;
		C->SetVisibility(bIn);
		if (!bIn)
		{
			continue;
		}
		const bool bBoot = Caught[i] == ESeaCatchType::YellowBoot;
		C->SetStaticMesh(CatchMeshes[FMath::Min(static_cast<int32>(Caught[i]), CatchMeshes.Num() - 1)]);
		const float Own = i * 2.399f; // the golden angle: no two in one place
		const float Beat = Clock * (bBoot ? 0.f : 15.f + 1.7f * (i % 4)) + Own;
		if (!bFull)
		{
			// Round and round under the net, their backs out of the water
			const float Way = Own + (bBoot ? 0.f : Clock * (i % 2 ? 0.9f : -1.1f));
			const float Out = (55.f + 17.f * (i % 5)) * FMath::Lerp(1.f, 0.14f, FMath::SmoothStep(0.f, 0.8f, Close)); // drawn in ahead of the net's edge
			const FVector Side(FMath::Cos(Way), FMath::Sin(Way), 0.0);
			const float Heading = FMath::RadiansToDegrees(Way) + (i % 2 ? 90.f : -90.f) + 16.f * FMath::Sin(Beat);
			C->SetRelativeTransform(FTransform(FRotator(0.f, Heading, bBoot ? 80.f : 10.f * FMath::Sin(Beat * 0.6f)), Side * Out - FVector(0.0, 0.0, 2.0 + 3.0 * (i % 2) + 2.5 * FMath::Sin(Beat * 0.35f) + 12.0 * Close), FVector(1.25f)));
		}
		else
		{
			// Heaped in the belly of the sack, thrashing
			const float Up = FMath::Clamp((i + 0.5f) / FMath::Max(1, Caught.Num()), 0.f, 1.f);
			const FVector At(17.0 * FMath::Cos(Own), 17.0 * FMath::Sin(Own), FMath::Lerp(-76.f, -42.f, Up));
			const FRotator Turn(34.f * FMath::Sin(Own * 3.f) + 12.f * FMath::Sin(Beat), FMath::RadiansToDegrees(Own) + 90.f + 14.f * FMath::Sin(Beat * 0.8f), 40.f * FMath::Cos(Own * 2.f));
			const FTransform In(Turn, At, FVector(1.f));
			FTransform World = In * Bag;
			World.SetScale3D(FVector(1.05f)); // the sack is squeezed, the fish are not
			C->SetRelativeTransform(World);
		}
	}

	// ---- water runs out of it as it comes up
	if (bHauled && bFull)
	{
		DripClock -= Dt * (0.4f + 0.6f * Pull);
		if (DripClock <= 0.f)
		{
			DripClock = Lift > 0.5f ? 0.09f : 0.32f;
			const FVector From = Bag.TransformPosition(FVector(0.0, 0.0, Lift > 0.5f ? -88.0 : -30.0));
			URYTactileFX::Burst(this, GetActorTransform().TransformPosition(From), Lift > 0.5f ? -FVector::UpVector : FVector::UpVector, FRYBurstParams::Splash(Lift > 0.5f ? 4 : 6));
		}
		if (Pull > 0.f && Creak.TryPlay(GetWorld()->GetTimeSeconds(), 1.1f))
		{
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Strain, GetActorLocation(), 0.18f + 0.05f * Caught.Num(), 0.85f);
		}
	}

	if (IsValid(Thrower) && Thrower->GetFishingNet())
	{
		DrawRope(Thrower->GetFishingNet()->GetRopeHand());
	}
}

void AFishingNet::DrawRope(const FVector& Hand)
{
	constexpr int32 Pieces = 10;
	if (RopePieces.IsEmpty())
	{
		UMaterialInterface* Plain = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
		UMaterialInstanceDynamic* Straw = UMaterialInstanceDynamic::Create(Plain, this);
		Straw->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.36f, 0.24f, 0.12f));
		for (int32 i = 0; i < Pieces; ++i)
		{
			UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
			C->SetStaticMesh(RopeMesh);
			C->SetMaterial(0, Straw);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCastShadow(false);
			C->SetupAttachment(RootComponent);
			C->RegisterComponent();
			RopePieces.Add(C);
		}
	}
	const FVector Top = (OpenMesh->IsVisible() ? OpenMesh : FullMesh)->GetComponentLocation();
	const bool bShow = Phase != EFishingNetPhase::Spilled;
	const float Long = FVector::Dist(Hand, Top);
	const bool bTaut = Phase == EFishingNetPhase::Hauled && Thrower && Thrower->GetFishingNet()->IsOn();
	const float Sag = Long * (bTaut ? 0.02f : 0.05f); // slack, but not under water: one must see where the net lies
	const FVector Low = 0.5 * (Hand + Top) - FVector(0.0, 0.0, 2.0 * Sag);
	auto Curve = [&](float T) { return FMath::Square(1.f - T) * Hand + 2.f * T * (1.f - T) * Low + FMath::Square(T) * Top; };
	const FVector Size = RopeMesh ? RopeMesh->GetBoundingBox().GetSize().ComponentMax(FVector(0.01)) : FVector(100.0);
	const bool bOwn = Thrower && Thrower->IsLocallyControlled();
	for (int32 i = 0; i < RopePieces.Num(); ++i)
	{
		// More pieces near the hand, where one sees them; there they are drawn as thin as the hand's own things
		const float T0 = FMath::Square(static_cast<float>(i) / Pieces), T1 = FMath::Square(static_cast<float>(i + 1) / Pieces);
		const FVector A = Curve(T0), B = Curve(T1);
		const float Thick = FMath::Lerp(bOwn ? 0.8f : 1.5f, 1.6f, FMath::Min(1.f, 4.f * T1));
		RopePieces[i]->SetVisibility(bShow && Long > 5.f);
		RopePieces[i]->SetWorldTransform(FTransform(FRotationMatrix::MakeFromZ((B - A).GetSafeNormal()).ToQuat(), 0.5 * (A + B),
			FVector(Thick / Size.X, Thick / Size.Y, (FVector::Dist(A, B) + 0.5) / Size.Z)));
	}
}

void AFishingNet::Debug_Picture(EFishingNetPhase InPhase, float InProgress, int32 Fish, float Seconds, const FVector& RopeEnd)
{
	if (!GetWorld() || GetWorld()->IsGameWorld())
	{
		return;
	}
	Phase = DrawnPhase = InPhase;
	Progress = InProgress;
	DrawnPhaseTime = Clock = 0.f;
	Caught.Reset();
	for (int32 i = 0; i < Fish; ++i)
	{
		Caught.Add(i == 4 ? ESeaCatchType::YellowBoot : i % 2 ? ESeaCatchType::Snapper : ESeaCatchType::Mackerel);
	}
	DrawnFish = Fish;
	for (float T = 0.f; T < Seconds; T += 1.f / 30.f)
	{
		Draw(1.f / 30.f);
	}
	DrawRope(RopeEnd);
}
