#include "WorkStations/SmeltingFurnace.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RocketYardTypes.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "TimerManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	const FVector MouthLocal(55.f, 0.f, 100.f);   // the fire light sits at the furnace mouth
	const float FurnaceReach = 350.f;             // how near one must stand to use the furnace, or its bellows
	const float BellowsReach = 260.f;
	const FName IronOreId(TEXT("IronOre"));
	const FName MetalSupportId(TEXT("MetalSupport"));
	const FLinearColor HeatCold(1.0f, 0.22f, 0.04f);
	const FLinearColor HeatBand(1.0f, 0.50f, 0.12f);
	const FLinearColor HeatHot(1.0f, 0.86f, 0.62f);

	FLinearColor HeatColor(float Heat)
	{
		return Heat < 0.6f ? FLinearColor::LerpUsingHSV(HeatCold, HeatBand, FMath::Clamp(Heat / 0.6f, 0.f, 1.f))
		                   : FLinearColor::LerpUsingHSV(HeatBand, HeatHot, FMath::Clamp((Heat - 0.6f) / 0.4f, 0.f, 1.f));
	}

	double FurnaceServerTime(const UWorld* World)
	{
		const AGameStateBase* State = World ? World->GetGameState() : nullptr;
		return State ? State->GetServerWorldTimeSeconds() : (World ? World->GetTimeSeconds() : 0.0);
	}

	/** Would AddLegalItem keep a plain item of this kind (else it drops it on the ground) */
	bool BasketHasRoom(const UCOMP_PrisonerStash* Stash, FName ItemId)
	{
		return Stash && (Stash->LegalBasket.Num() < UCOMP_PrisonerStash::MaxLegalSlots
			|| Stash->LegalBasket.ContainsByPredicate([ItemId](const FInventoryItemData& I) { return I.ItemId == ItemId && I.HiddenContrabandId.IsNone(); }));
	}

	void GiveMetal(UCOMP_PrisonerStash* Stash, APC_PrisonerController* PC, int32 Count)
	{
		FInventoryItemData MetalItem;
		MetalItem.ItemId = MetalSupportId;
		MetalItem.DisplayName = FText::FromString(TEXT("Metal Destek"));
		MetalItem.Category = EItemCategory::LegalQuota;
		MetalItem.BaseValue = 55;
		MetalItem.QuotaValue = 0;
		MetalItem.Quantity = Count;
		Stash->AddLegalItem(MetalItem);
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("Tas Ocagindan +%d METAL DESTEK alindi! (Maden iskeletinde kullan)"), Count)), ENotifySeverity::Success);
		}
	}
}

// =====================================================================================================================
// ASmeltingFurnace
// =====================================================================================================================

ASmeltingFurnace::ASmeltingFurnace()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	FurnaceMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FurnaceMesh"));
	FurnaceMesh->SetCollisionProfileName(TEXT("BlockAll"));
	RootComponent = FurnaceMesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> MeshFinder(TEXT("/Game/Art/MineElevator/SM_MineFurnace.SM_MineFurnace"));
	if (MeshFinder.Succeeded())
	{
		FurnaceMesh->SetStaticMesh(MeshFinder.Object);
	}

	FireLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FireLight"));
	FireLight->SetupAttachment(FurnaceMesh);
	FireLight->SetRelativeLocation(FVector(55.f, 0.f, 115.f));
	FireLight->SetIntensityUnits(ELightUnits::Lumens);
	FireLight->SetIntensity(180.f);
	FireLight->SetAttenuationRadius(420.f);
	FireLight->SetLightColor(FLinearColor(1.0f, 0.46f, 0.12f));
	FireLight->SetCastShadows(false);

	// G-15: the coals in the mouth, glowing with the heat (a flat engine sphere until art gives a mesh)
	EmberGlow = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("EmberGlow"));
	EmberGlow->SetupAttachment(FurnaceMesh);
	EmberGlow->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	EmberGlow->SetCastShadow(false);
	EmberGlow->SetRelativeLocation(MouthLocal + FVector(-6.f, 0.f, -8.f));
	EmberGlow->SetRelativeScale3D(FVector(0.18f, 0.42f, 0.10f));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (Sphere.Succeeded())
	{
		EmberGlow->SetStaticMesh(Sphere.Object);
	}

	static ConstructorHelpers::FObjectFinder<USoundBase> BellSfx(TEXT("/Game/Audio/Environment/SFX_Mine_TimberHammer.SFX_Mine_TimberHammer"));
	if (BellSfx.Succeeded()) { SmeltCompleteSound = BellSfx.Object; }

	BellowsClass = ASmeltingBellows::StaticClass();
}

void ASmeltingFurnace::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASmeltingFurnace, QueuedIronOre);
	DOREPLIFETIME(ASmeltingFurnace, ReadyMetalSupports);
	DOREPLIFETIME(ASmeltingFurnace, SmeltStartServerTime);
	DOREPLIFETIME(ASmeltingFurnace, Bellows);
	DOREPLIFETIME(ASmeltingFurnace, SmeltsDone);
}

void ASmeltingFurnace::BeginPlay()
{
	Super::BeginPlay();
	Heat = IsMelting() ? MeltHeat : IdleHeat;

	if (EmberGlowMesh && EmberGlow)
	{
		// an art ember piece is sized by its artist (the sphere scale is for the stand-in) and glows through its own material
		EmberGlow->SetStaticMesh(EmberGlowMesh);
		EmberGlow->SetRelativeScale3D(FVector::OneVector);
		if (URYTactileFX::ShowsCosmetics(this))
		{
			EmberMID = EmberGlow->CreateAndSetMaterialInstanceDynamic(0);
		}
	}
	else if (EmberGlow && URYTactileFX::ShowsCosmetics(this))
	{
		EmberMID = URYTactileFX::Paint(EmberGlow, HeatColor(Heat), 2.f);
	}

	if (HasAuthority())
	{
		SpawnBellows();
	}
	// the tick only draws the fire
	SetActorTickEnabled(URYTactileFX::ShowsCosmetics(this));
	OnRep_ReadyMetal(); // a late joiner sees the bar that waits here
}

void ASmeltingFurnace::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* W = GetWorld())
	{
		W->GetTimerManager().ClearTimer(BellowsCheckTimer);
		W->GetTimerManager().ClearTimer(PourTimer);
		W->GetTimerManager().ClearTimer(SmeltTimer);
	}
	if (HasAuthority() && Bellows)
	{
		Bellows->Destroy();
		Bellows = nullptr;
	}
	Super::EndPlay(EndPlayReason);
}

void ASmeltingFurnace::GatherNearProps(TArray<FBox>& Out, float Radius) const
{
	// Props near the furnace (crates, barrels...). They often have only complex collision, which overlap tests and
	// traces started inside them miss; their bounds do not. Huge things (the cave shell, the floor) are left to traces.
	Out.Reset();
	UWorld* W = GetWorld();
	if (!W)
	{
		return;
	}
	for (TActorIterator<AActor> It(W); It; ++It)
	{
		AActor* A = *It;
		if (!A || A == this || A == Bellows || Cast<APawn>(A))
		{
			continue;
		}
		A->ForEachComponent<UPrimitiveComponent>(false, [&](UPrimitiveComponent* C)
		{
			if (C->IsCollisionEnabled() && C->GetCollisionResponseToChannel(ECC_Visibility) == ECR_Block)
			{
				const FBox Bx = C->Bounds.GetBox();
				if (Bx.GetExtent().GetMax() < 400.f && Bx.ComputeSquaredDistanceToPoint(GetActorLocation()) < Radius * Radius)
				{
					Out.Add(Bx);
				}
			}
		});
	}
}

bool ASmeltingFurnace::IsBellowsSpotClear(const FVector& At, const TArray<FBox>& Props, float& OutFloorZ) const
{
	UWorld* W = GetWorld();
	FCollisionQueryParams TP(SCENE_QUERY_STAT(BellowsSpot), true, this);
	if (Bellows)
	{
		TP.AddIgnoredActor(Bellows);
	}
	for (TActorIterator<APawn> It(W); It; ++It)
	{
		TP.AddIgnoredActor(*It); // a player standing there is no wall
	}
	OutFloorZ = GetActorLocation().Z;
	FHitResult Floor;
	if (W->LineTraceSingleByChannel(Floor, At + FVector(0.f, 0.f, 50.f), At - FVector(0.f, 0.f, 150.f), ECC_Visibility, TP))
	{
		OutFloorZ = Floor.ImpactPoint.Z;
	}
	if (FMath::Abs(OutFloorZ - GetActorLocation().Z) > 60.f)
	{
		return false; // a ledge or a hole, not the furnace's floor
	}
	const FVector Mid(At.X, At.Y, OutFloorZ + 60.f);
	const FVector ToMouth = (MouthLocation() - Mid).GetSafeNormal2D();
	const FVector Side(-ToMouth.Y, ToMouth.X, 0.f);
	const FVector WorkerFeet = Mid - ToMouth * 115.f;
	const float FloorZ = OutFloorZ;
	// room for the bellows and for its worker behind it, and the worker's eye sees the boards
	const FBox FootBox = FBox::BuildAABB(Mid, FVector(60.f, 60.f, 55.f));
	const FBox WorkerBox = FBox::BuildAABB(FVector(WorkerFeet.X, WorkerFeet.Y, FloorZ + 95.f), FVector(38.f, 38.f, 85.f));
	for (const FBox& Bx : Props)
	{
		if (Bx.Intersect(FootBox) || Bx.Intersect(WorkerBox))
		{
			return false;
		}
	}
	auto Clear = [&](const FVector& C, float HalfLen, float HalfWide, float Top) -> bool
	{
		for (int32 a = -2; a <= 2; ++a)
		{
			for (int32 b = -1; b <= 1; ++b)
			{
				const FVector P = C + ToMouth * (HalfLen * a / 2.f) + Side * (HalfWide * b);
				FHitResult H;
				if (W->LineTraceSingleByChannel(H, FVector(P.X, P.Y, FloorZ + Top), FVector(P.X, P.Y, FloorZ + 8.f), ECC_Visibility, TP))
				{
					return false;
				}
			}
		}
		return true;
	};
	FHitResult Eye;
	return Clear(Mid, 55.f, 30.f, 140.f) && Clear(WorkerFeet, 30.f, 30.f, 190.f)
		&& !W->LineTraceSingleByChannel(Eye, FVector(WorkerFeet.X, WorkerFeet.Y, FloorZ + 160.f), Mid, ECC_Visibility, TP);
}

bool ASmeltingFurnace::FindBellowsSpot(FVector& OutLoc, FRotator& OutRot) const
{
	FVector LocalMin(-60.f, -60.f, 0.f), LocalMax(60.f, 60.f, 160.f);
	if (FurnaceMesh && FurnaceMesh->GetStaticMesh())
	{
		const FBox B = FurnaceMesh->GetStaticMesh()->GetBoundingBox();
		const FVector S = FurnaceMesh->GetRelativeScale3D();
		LocalMin = B.Min * S;
		LocalMax = B.Max * S;
	}
	const FTransform Xf = GetActorTransform();
	const FVector Mouth = MouthLocation();
	// candidates on rings round the furnace, nearest to its mouth first
	const float Reach = FMath::Max(FMath::Max(LocalMax.X, -LocalMin.X), FMath::Max(LocalMax.Y, -LocalMin.Y));
	TArray<FVector> Spots;
	for (const float R : { Reach + 70.f, Reach + 120.f, Reach + 180.f })
	{
		for (int32 i = 0; i < 16; ++i)
		{
			const float A = FMath::DegreesToRadians(i * 22.5f);
			Spots.Add(Xf.TransformPosition(FVector(FMath::Cos(A) * R, FMath::Sin(A) * R, 0.f)));
		}
	}
	Spots.Sort([&Mouth](const FVector& A, const FVector& B) { return FVector::DistSquared2D(A, Mouth) < FVector::DistSquared2D(B, Mouth); });
	TArray<FBox> Props;
	GatherNearProps(Props, Reach + 420.f);

	bool bFound = false;
	OutLoc = Xf.TransformPosition(FVector(LocalMax.X * 0.35f, LocalMax.Y + 70.f, 0.f));
	float FloorZ = GetActorLocation().Z;
	for (const FVector& At : Spots)
	{
		if (IsBellowsSpotClear(At, Props, FloorZ))
		{
			OutLoc = FVector(At.X, At.Y, FloorZ);
			bFound = true;
			break;
		}
	}
	OutRot = FRotator(0.f, (Mouth - OutLoc).GetSafeNormal2D().Rotation().Yaw, 0.f);
	return bFound;
}

void ASmeltingFurnace::SpawnBellows()
{
	UWorld* W = GetWorld();
	if (!W || Bellows || !BellowsClass)
	{
		return;
	}
	FVector Loc;
	FRotator Rot;
	const bool bFound = FindBellowsSpot(Loc, Rot);
	FActorSpawnParameters SP;
	SP.Owner = this;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Bellows = W->SpawnActor<ASmeltingBellows>(BellowsClass, Loc, Rot, SP);
	if (Bellows)
	{
		Bellows->InitForFurnace(this);
		UE_LOG(LogTemp, Log, TEXT("[G-15] Furnace %s: bellows at %s (%s)"), *GetName(), *Loc.ToCompactString(), bFound ? TEXT("free spot") : TEXT("no free spot, default side"));
	}
	// Props near the furnace may switch on later (the cave wakes its props when a player comes in): look again now and
	// then while nobody works here, and move it if its spot got blocked
	W->GetTimerManager().SetTimer(BellowsCheckTimer, this, &ASmeltingFurnace::RecheckBellowsSpot, 1.5f, true);
}

void ASmeltingFurnace::RecheckBellowsSpot()
{
	UWorld* W = GetWorld();
	if (!W)
	{
		return;
	}
	if (!Bellows || BellowsChecksLeft <= 0)
	{
		W->GetTimerManager().ClearTimer(BellowsCheckTimer);
		return;
	}
	if (IsMelting())
	{
		return;
	}
	// The props only wake while a player is near, so only those looks count toward the limit (cheap when nobody is)
	bool bPlayerNear = false;
	for (FConstPlayerControllerIterator It = W->GetPlayerControllerIterator(); It && !bPlayerNear; ++It)
	{
		const APawn* P = It->Get() ? It->Get()->GetPawn() : nullptr;
		bPlayerNear = P && FVector::DistSquared(P->GetActorLocation(), GetActorLocation()) < FMath::Square(2500.f);
	}
	if (!bPlayerNear)
	{
		return;
	}
	--BellowsChecksLeft;
	TArray<FBox> Props;
	GatherNearProps(Props, 900.f);
	float FloorZ = 0.f;
	if (IsBellowsSpotClear(Bellows->GetActorLocation(), Props, FloorZ))
	{
		return;
	}
	FVector Loc;
	FRotator Rot;
	if (FindBellowsSpot(Loc, Rot))
	{
		Bellows->SetActorLocationAndRotation(Loc, Rot);
		UE_LOG(LogTemp, Log, TEXT("[G-15] Furnace %s: bellows moved to %s (its spot got blocked, t=%.1f s)"), *GetName(), *Loc.ToCompactString(), GetWorld()->GetTimeSeconds());
		BellowsChecksLeft = FMath::Min(BellowsChecksLeft, 10); // moved once: a few more looks, then it stays
	}
}

FVector ASmeltingFurnace::MouthLocation() const
{
	return GetActorTransform().TransformPosition(MouthLocal);
}

FVector ASmeltingFurnace::ChimneyTop() const
{
	if (FurnaceMesh)
	{
		const FBoxSphereBounds B = FurnaceMesh->Bounds;
		return B.Origin + FVector(0.f, 0.f, B.BoxExtent.Z);
	}
	return GetActorLocation() + FVector(0.f, 0.f, 220.f);
}

float ASmeltingFurnace::GetSmeltProgress() const
{
	return IsMelting() ? FMath::Clamp(static_cast<float>((FurnaceServerTime(GetWorld()) - SmeltStartServerTime) / FMath::Max(SmeltDurationSec, 0.1f)), 0.f, 1.f) : 0.f;
}

float ASmeltingFurnace::GetFireLightIntensity() const
{
	return FireLight ? FireLight->Intensity : 0.f;
}

void ASmeltingFurnace::Debug_QueueOre(int32 Count)
{
	for (int32 i = 0; HasAuthority() && i < Count; ++i)
	{
		ServerAddOre(nullptr);
	}
}

void ASmeltingFurnace::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Target = IsMelting() ? MeltHeat : IdleHeat;
	Heat = FMath::FInterpConstantTo(Heat, Target, DeltaSeconds, Target > Heat ? HeatRisePerSec : HeatFallPerSec);
	UpdateFireLook(DeltaSeconds);
}

void ASmeltingFurnace::UpdateFireLook(float DeltaSeconds)
{
	const float TimeSec = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
	const float Flicker = FMath::Sin(TimeSec * 12.f) * 0.6f + FMath::Cos(TimeSec * 19.f) * 0.4f;
	const FLinearColor Col = HeatColor(Heat);
	if (FireLight)
	{
		const float Base = 110.f + 1500.f * FMath::Pow(Heat, 1.6f);
		FireLight->SetIntensity(FMath::Max(60.f, Base * (1.f + 0.12f * Flicker)));
		FireLight->SetLightColor(Col);
		FireLight->SetAttenuationRadius(380.f + 320.f * Heat);
	}
	if (EmberMID)
	{
		EmberMID->SetVectorParameterValue(TEXT("Color"), Col);
		EmberMID->SetScalarParameterValue(TEXT("Glow"), 1.5f + 14.f * Heat * Heat + 0.8f * Flicker * Heat);
	}

	const FVector Mouth = MouthLocation();
	SmokeClock -= DeltaSeconds;
	RoarClock -= DeltaSeconds;
	EmberClock -= DeltaSeconds;
	if (IsMelting() && SmokeClock <= 0.f)
	{
		SmokeClock = 1.2f;
		URYTactileFX::Burst(this, ChimneyTop(), FVector::UpVector, FRYBurstParams::Smoke(FLinearColor(0.3f, 0.29f, 0.28f), 4), ChimneySmokeNiagara);
	}
	if (IsMelting() && EmberClock <= 0.f)
	{
		EmberClock = 0.4f;
		URYTactileFX::Burst(this, Mouth, (GetActorForwardVector() * 0.4f + FVector::UpVector).GetSafeNormal(), FRYBurstParams::Embers(3));
	}
	if (Heat > 0.3f && RoarClock <= 0.f)
	{
		RoarClock = 1.1f;
		URYTactileFX::Sound(this, FireRoarSound, ERYProcSfx::Hiss, Mouth, 0.12f + 0.45f * Heat, 0.40f + 0.35f * Heat);
	}
}

void ASmeltingFurnace::OnRep_ReadyMetal()
{
	if (!HasActorBegunPlay() && !IsActorBeginningPlay())
	{
		return; // BeginPlay calls it
	}
	if (ReadyMetalSupports == 0)
	{
		if (PourIngot)
		{
			PourIngot->SetVisibility(false); // the metal was taken: so was the bar
		}
	}
	else if (URYTactileFX::ShowsCosmetics(this) && !(PourIngot && PourIngot->IsVisible()))
	{
		PlaceIngot();
		SetIngotCooling(1.f);
	}
}

void ASmeltingFurnace::OnRep_SmeltsDone()
{
	// a player who just joined gets the count with the furnace itself: that is no smelt finishing now
	if (!JustJoined())
	{
		PlaySmeltDoneFx();
	}
}

void ASmeltingFurnace::PlaySmeltDoneFx()
{
	// G-15 fix: this used to play on the server only; now every machine plays it from the replicated count
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	++LocalSmeltDoneFx;
	const FVector At = GetActorLocation() + FVector(0.f, 0.f, 80.f);
	if (SmeltCompleteSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, SmeltCompleteSound, At, 1.0f, 1.15f);
	}
	else
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, At, 0.9f, 0.7f);
	}
	URYTactileFX::Flash(this, MouthLocation(), FLinearColor(1.f, 0.7f, 0.3f), 2200.f, 380.f, 0.35f, 0.3f);
	URYTactileFX::Burst(this, MouthLocation(), (GetActorForwardVector() + FVector::UpVector).GetSafeNormal(), FRYBurstParams::Sparks(14));
	PlayPourFx();
}

FVector ASmeltingFurnace::PlaceIngot()
{
	// where the bar lies: in front of the mouth, on whatever ground is there
	const FVector Mouth = MouthLocation();
	const FVector Fwd = GetActorForwardVector().GetSafeNormal2D();
	FVector Bar = Mouth + Fwd * 38.f;
	FHitResult Hit;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(SmeltPour), false, this);
	if (Bellows)
	{
		Q.AddIgnoredActor(Bellows);
	}
	// by object type: cave floors do not always block the visibility channel
	FCollisionObjectQueryParams Obj;
	Obj.AddObjectTypesToQuery(ECC_WorldStatic);
	Obj.AddObjectTypesToQuery(ECC_WorldDynamic);
	if (GetWorld()->LineTraceSingleByObjectType(Hit, Bar + FVector(0.f, 0.f, 40.f), Bar - FVector(0.f, 0.f, 400.f), Obj, Q))
	{
		Bar = Hit.ImpactPoint;
	}
	else
	{
		Bar.Z = GetActorLocation().Z;
	}
	if (!PourIngot)
	{
		PourIngot = MakePourPart(TEXT("PourIngot"), MoltenIngotMesh ? MoltenIngotMesh.Get() : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
		// an art bar keeps its own look; the glow is laid over it only for the engine cube
		PourIngotMID = MoltenIngotMesh ? nullptr : URYTactileFX::Paint(PourIngot, FLinearColor(1.f, 0.5f, 0.1f), 4.f);
	}
	PourIngot->SetWorldLocationAndRotation(Bar + FVector(0.f, 0.f, 2.5f), Fwd.Rotation());
	PourIngot->SetWorldScale3D(MoltenIngotMesh ? FVector(1.f) : FVector(0.22f, 0.1f, 0.05f));
	PourIngot->SetVisibility(true);
	return Bar;
}

UStaticMeshComponent* ASmeltingFurnace::MakePourPart(const TCHAR* Name, UStaticMesh* Mesh)
{
	UStaticMeshComponent* M = NewObject<UStaticMeshComponent>(this, Name);
	M->SetupAttachment(GetRootComponent());
	M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	M->SetCastShadow(false);
	M->SetStaticMesh(Mesh);
	M->RegisterComponent();
	return M;
}

void ASmeltingFurnace::SetIngotCooling(float Cool)
{
	LocalIngotGlow = 1.f - Cool;
	if (PourIngotMID)
	{
		const FLinearColor Hot(1.f, 0.62f, 0.2f), Red(0.75f, 0.12f, 0.03f), Cold(0.16f, 0.16f, 0.17f);
		const FLinearColor Col = Cool < 0.5f ? FMath::Lerp(Hot, Red, Cool * 2.f) : FMath::Lerp(Red, Cold, (Cool - 0.5f) * 2.f);
		PourIngotMID->SetVectorParameterValue(TEXT("Color"), Col);
		PourIngotMID->SetScalarParameterValue(TEXT("Glow"), FMath::Lerp(4.f, 0.15f, Cool));
	}
}

void ASmeltingFurnace::PlayPourFx()
{
	UWorld* W = GetWorld();
	if (!W)
	{
		return;
	}
	const FVector Bar = PlaceIngot();
	SetIngotCooling(0.f);
	if (!PourStream)
	{
		PourStream = MakePourPart(TEXT("PourStream"), LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder")));
		URYTactileFX::Paint(PourStream, FLinearColor(1.f, 0.55f, 0.12f), 6.f);
	}
	// the stream: from the mouth's lip down to the bar (a 100 cm engine cylinder stretched along Z)
	const FVector Lip = MouthLocation() + GetActorForwardVector().GetSafeNormal2D() * 10.f - FVector(0.f, 0.f, 6.f);
	const FVector Top = Bar + FVector(0.f, 0.f, 4.f);
	const FVector Mid = (Lip + Top) * 0.5f;
	const float Len = FMath::Max(FVector::Dist(Lip, Top), 5.f);
	PourStream->SetWorldLocationAndRotation(Mid, FRotationMatrix::MakeFromZ((Lip - Top).GetSafeNormal()).Rotator());
	PourStream->SetWorldScale3D(FVector(0.05f, 0.05f, Len / 100.f));
	PourStream->SetVisibility(true);
	URYTactileFX::Burst(this, Top, FVector::UpVector, FRYBurstParams::Steam(8));
	URYTactileFX::Burst(this, Top, FVector::UpVector, FRYBurstParams::Embers(6));
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Sizzle, Top, 0.8f, 0.85f);
	URYTactileFX::Flash(this, Top + FVector(0.f, 0.f, 10.f), FLinearColor(1.f, 0.55f, 0.15f), 1600.f, 220.f, 1.2f, 0.25f);
	++LocalPoursShown;
	PourStartTime = W->GetTimeSeconds();
	W->GetTimerManager().SetTimer(PourTimer, this, &ASmeltingFurnace::TickPourFx, 0.05f, true);
}

void ASmeltingFurnace::TickPourFx()
{
	UWorld* W = GetWorld();
	if (!W)
	{
		return;
	}
	const float T = static_cast<float>(W->GetTimeSeconds() - PourStartTime);
	// the stream runs for a second, thinning as it ends
	if (PourStream)
	{
		const bool bRun = T < 1.f;
		PourStream->SetVisibility(bRun);
		if (bRun)
		{
			FVector S = PourStream->GetComponentScale();
			const float W2 = 0.05f * (1.f - 0.6f * T) * (0.9f + 0.2f * FMath::Sin(T * 40.f));
			PourStream->SetWorldScale3D(FVector(W2, W2, S.Z));
		}
	}
	// the bar: white-orange, then red, then dark metal
	const float Cool = FMath::Clamp((T - 0.8f) / FMath::Max(IngotCoolSeconds, 0.5f), 0.f, 1.f);
	SetIngotCooling(Cool);
	// set: the dark bar stays on the ground while metal waits here; its player took it along otherwise
	if (Cool >= 1.f)
	{
		if (ReadyMetalSupports == 0 && PourIngot)
		{
			PourIngot->SetVisibility(false);
		}
		W->GetTimerManager().ClearTimer(PourTimer);
	}
}

// ---------------------------------------------------------------------------------------------------------------
// Server
// ---------------------------------------------------------------------------------------------------------------

UCOMP_PrisonerStash* ASmeltingFurnace::FindStashNear(const AController* Player, float Range) const
{
	const ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	return Stash && !Prisoner->IsTased() && !Stash->bIsInSolitaryCell // (a fainted player counts as tased)
		&& FVector::Dist(Prisoner->GetActorLocation(), GetActorLocation()) <= Range ? Stash : nullptr;
}

void ASmeltingFurnace::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!HasAuthority() || !PC || !PC->GetPawn() || !GetWorld())
	{
		return;
	}
	// Server: who - an upright prisoner; how far - the furnace or its bellows in reach by the server's measure;
	// how often - once per 0.25 s each
	const bool bAtBellows = Bellows && FVector::Dist(PC->GetPawn()->GetActorLocation(), Bellows->GetActorLocation()) <= BellowsReach;
	UCOMP_PrisonerStash* Stash = FindStashNear(PC, bAtBellows ? UE_BIG_NUMBER : FurnaceReach);
	if (!Stash)
	{
		return;
	}
	{
		const double Now = GetWorld()->GetTimeSeconds();
		if (LastUseBy.Num() > 16)
		{
			for (auto It = LastUseBy.CreateIterator(); It; ++It)
			{
				if (!It->Key.IsValid()) { It.RemoveCurrent(); }
			}
		}
		double* Last = LastUseBy.Find(Interactor);
		if (Last && Now - *Last < 0.25)
		{
			return;
		}
		LastUseBy.Add(Interactor, Now);
	}

	// 1) Metal that waits here is taken first, all of it
	if (ReadyMetalSupports > 0)
	{
		if (!BasketHasRoom(Stash, MetalSupportId))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Sepet dolu! Metal Destek ocakta bekliyor, yer acinca [E] ile al.")), ENotifySeverity::Warning);
			return;
		}
		const int32 Taken = ReadyMetalSupports;
		SetReadyMetal(0);
		GiveMetal(Stash, PC, Taken);
		return;
	}

	// 2) One ore from the basket goes in
	if (QueuedIronOre >= MaxQueuedOre)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Ocak dolu, biraz bekle.")), ENotifySeverity::Warning);
		return;
	}
	if (!Stash->TryConsumeItem(false, IronOreId, 1))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Eritmek icin DEMIR CEVHERI lazim! Magara 2. odadan demir kaz.")), ENotifySeverity::Warning);
		return;
	}
	ServerAddOre(PC);
	PC->Client_ShowStatusMessage(FText::FromString(QueuedIronOre > 1
		? FString::Printf(TEXT("Demir cevheri ocaga atildi. Onunde %d cevher var."), QueuedIronOre - 1)
		: FString(TEXT("Demir cevheri ocaga atildi, eriyor..."))));
}

void ASmeltingFurnace::ServerAddOre(APC_PrisonerController* By)
{
	OreOwners.Add(By);
	QueuedIronOre = OreOwners.Num();
	if (QueuedIronOre == 1)
	{
		ServerStartSmelt();
	}
	ForceNetUpdate();
}

void ASmeltingFurnace::ServerStartSmelt()
{
	SmeltStartServerTime = FurnaceServerTime(GetWorld());
	GetWorld()->GetTimerManager().SetTimer(SmeltTimer, this, &ASmeltingFurnace::ServerFinishSmelt, FMath::Max(SmeltDurationSec, 0.1f), false);
}

void ASmeltingFurnace::ServerFinishSmelt()
{
	if (OreOwners.Num() == 0)
	{
		return;
	}
	APC_PrisonerController* Loader = OreOwners[0].Get();
	OreOwners.RemoveAt(0);
	QueuedIronOre = OreOwners.Num();

	UCOMP_PrisonerStash* Stash = FindStashNear(Loader, DeliverRange);
	if (BasketHasRoom(Stash, MetalSupportId))
	{
		GiveMetal(Stash, Loader, 1);
	}
	else
	{
		SetReadyMetal(ReadyMetalSupports + 1);
		if (Loader)
		{
			Loader->Client_ShowStatusMessage(FText::FromString(Stash
				? TEXT("Sepet dolu! Metal Destek ocakta bekliyor, yer acinca [E] ile al.")
				: TEXT("Demir eridi, Metal Destek ocakta bekliyor. [E] ile al.")), ENotifySeverity::Warning);
		}
	}
	++SmeltsDone;
	OnRep_SmeltsDone(); // the listen-server host gets no OnRep
	if (QueuedIronOre > 0)
	{
		ServerStartSmelt();
	}
	ForceNetUpdate();
}

void ASmeltingFurnace::SetReadyMetal(int32 NewValue)
{
	ReadyMetalSupports = NewValue;
	OnRep_ReadyMetal(); // the listen-server host gets no OnRep
	ForceNetUpdate();
}

FText ASmeltingFurnace::GetInteractPrompt_Implementation() const
{
	if (ReadyMetalSupports > 0)
	{
		return FText::FromString(FString::Printf(TEXT("[E] Metal Destek Al (%d Hazir)"), ReadyMetalSupports));
	}
	if (IsMelting())
	{
		return FText::FromString(FString::Printf(TEXT("[E] Demir Ekle (Eriyor: %%%d | Ocakta: %d)"), FMath::RoundToInt(GetSmeltProgress() * 100.f), QueuedIronOre));
	}
	return FText::FromString(TEXT("[E] Tas Ocagi: Demir Cevheri Erit (1 Demir -> 1 Metal Destek)"));
}

// =====================================================================================================================
// ASmeltingBellows
// =====================================================================================================================

namespace
{
	const float BoardLen = 70.f;
	const float BoardWide = 36.f;
	const float StandTop = 46.f;
	const float StrokesPerSec = 1.5f;
}

ASmeltingBellows::ASmeltingBellows()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;
	SetReplicatingMovement(true);

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cyl(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	auto Make = [&](const TCHAR* Name, UStaticMesh* Mesh, bool bSolid) -> UStaticMeshComponent*
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Root);
		C->SetStaticMesh(Mesh);
		C->SetCanEverAffectNavigation(false);
		if (bSolid)
		{
			C->SetCollisionProfileName(TEXT("BlockAll"));
		}
		else
		{
			// [E] finds it (Visibility), nobody bumps into it
			C->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
			C->SetCollisionResponseToAllChannels(ECR_Ignore);
			C->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		}
		return C;
	};
	UStaticMesh* CubeMesh = Cube.Succeeded() ? Cube.Object : nullptr;
	UStaticMesh* CylMesh = Cyl.Succeeded() ? Cyl.Object : nullptr;

	Stand = Make(TEXT("Stand"), CubeMesh, true);
	Stand->SetRelativeLocation(FVector(-5.f, 0.f, StandTop * 0.5f));
	Stand->SetRelativeScale3D(FVector(0.62f, 0.42f, StandTop / 100.f));

	BottomBoard = Make(TEXT("BottomBoard"), CubeMesh, false);
	BottomBoard->SetRelativeLocation(FVector(0.f, 0.f, StandTop + 1.5f));
	BottomBoard->SetRelativeScale3D(FVector(BoardLen / 100.f, BoardWide / 100.f, 0.03f));

	TopBoard = Make(TEXT("TopBoard"), CubeMesh, false);
	TopBoard->SetRelativeScale3D(FVector(BoardLen / 100.f, BoardWide / 100.f, 0.03f));

	Bag = Make(TEXT("Bag"), CubeMesh, false);
	Nozzle = Make(TEXT("Nozzle"), CylMesh, false);
	Nozzle->SetRelativeRotation(FRotator(-90.f, 0.f, 0.f));
	Nozzle->SetRelativeLocation(FVector(BoardLen * 0.5f + 18.f, 0.f, StandTop + 6.f));
	Nozzle->SetRelativeScale3D(FVector(0.07f, 0.07f, 0.38f));

	Handle = Make(TEXT("Handle"), CylMesh, false);
	Handle->SetRelativeScale3D(FVector(0.05f, 0.05f, 0.30f));
}

void ASmeltingBellows::BeginPlay()
{
	Super::BeginPlay();
	if (BellowsBodyMesh && Stand)
	{
		// art gave a whole bellows: show it on the stand, keep the code boards hidden (a BP can animate its own)
		Stand->SetStaticMesh(BellowsBodyMesh);
		Stand->SetRelativeScale3D(FVector(1.f));
		Stand->SetRelativeLocation(FVector::ZeroVector);
		bArtBody = true;
		for (UStaticMeshComponent* C : { BottomBoard.Get(), TopBoard.Get(), Bag.Get(), Nozzle.Get(), Handle.Get() })
		{
			if (C)
			{
				C->SetVisibility(false);
				C->SetCollisionEnabled(ECollisionEnabled::NoCollision); // hidden boards must not catch the [E] trace
			}
		}
		return;
	}
	if (URYTactileFX::ShowsCosmetics(this))
	{
		URYTactileFX::Paint(Stand, FLinearColor(0.26f, 0.25f, 0.23f));
		URYTactileFX::Paint(BottomBoard, FLinearColor(0.36f, 0.22f, 0.11f));
		URYTactileFX::Paint(TopBoard, FLinearColor(0.40f, 0.25f, 0.13f));
		URYTactileFX::Paint(Bag, FLinearColor(0.16f, 0.09f, 0.05f));
		URYTactileFX::Paint(Nozzle, FLinearColor(0.12f, 0.12f, 0.13f));
		URYTactileFX::Paint(Handle, FLinearColor(0.30f, 0.19f, 0.10f));
	}
}

void ASmeltingBellows::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASmeltingBellows, Furnace);
}

void ASmeltingBellows::Interact_Implementation(AController* Interactor)
{
	// the furnace asks who, how far and how often
	if (HasAuthority() && Furnace)
	{
		IInteractableInterface::Execute_Interact(Furnace, Interactor);
	}
}

FText ASmeltingBellows::GetInteractPrompt_Implementation() const
{
	return Furnace ? IInteractableInterface::Execute_GetInteractPrompt(Furnace) : FText::GetEmpty();
}

void ASmeltingBellows::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const bool bPumping = Furnace && Furnace->IsMelting();
	// Every machine: the boards open and close while ore melts, a whoosh and a puff at the nozzle on each squeeze
	if (bPumping)
	{
		StrokePhase += DeltaSeconds * StrokesPerSec * 2.f * PI;
	}
	else
	{
		// rest open
		const float Rest = FMath::Fmod(StrokePhase, 2.f * PI);
		StrokePhase += (Rest < PI ? -Rest : (2.f * PI - Rest)) * FMath::Min(1.f, DeltaSeconds * 3.f);
	}
	const float Open = 0.5f + 0.5f * FMath::Cos(StrokePhase); // 1 open, 0 squeezed
	const float Angle = 4.f + 16.f * Open;
	const FVector Hinge(BoardLen * 0.5f, 0.f, StandTop + 3.f);
	const FRotator R(-Angle, 0.f, 0.f);
	if (TopBoard && !bArtBody)
	{
		TopBoard->SetRelativeLocationAndRotation(Hinge + R.RotateVector(FVector(-BoardLen * 0.5f, 0.f, 1.5f)), R);
	}
	if (Handle && !bArtBody)
	{
		Handle->SetRelativeLocationAndRotation(Hinge + R.RotateVector(FVector(-BoardLen - 6.f, 0.f, 2.f)), R + FRotator(0.f, 0.f, 90.f));
	}
	if (Bag && !bArtBody)
	{
		const float H = FMath::Max(1.f, BoardLen * 0.8f * FMath::Sin(FMath::DegreesToRadians(Angle)));
		Bag->SetRelativeLocation(FVector(BoardLen * 0.5f - BoardLen * 0.55f, 0.f, StandTop + 3.f + H * 0.5f));
		Bag->SetRelativeScale3D(FVector(BoardLen * 0.7f / 100.f, (BoardWide - 4.f) / 100.f, H / 100.f));
	}

	const float Sign = FMath::Sin(StrokePhase) >= 0.f ? 1.f : -1.f;
	if (bPumping && Sign > 0.f && LastStrokeSign < 0.f && URYTactileFX::ShowsCosmetics(this))
	{
		// the squeeze starts: air out of the nozzle into the fire
		++LocalPumpStrokes;
		const FVector Tip = GetActorTransform().TransformPosition(FVector(BoardLen * 0.5f + 38.f, 0.f, StandTop + 6.f));
		URYTactileFX::Sound(this, PumpSound, ERYProcSfx::Pump, Tip, 0.7f, FMath::FRandRange(0.92f, 1.08f));
		FRYBurstParams Puff = FRYBurstParams::Dust(FLinearColor(0.35f, 0.3f, 0.26f), 4);
		Puff.Speed = 220.f;
		Puff.ConeDegrees = 18.f;
		Puff.Gravity = 0.f;
		Puff.SizeCm = 2.5f;
		Puff.EndSizeScale = 2.2f;
		Puff.Life = 0.35f;
		URYTactileFX::Burst(this, Tip, GetActorForwardVector(), Puff);
		URYTactileFX::Burst(this, Furnace->GetActorTransform().TransformPosition(MouthLocal), FVector::UpVector, FRYBurstParams::Embers(4));
	}
	LastStrokeSign = Sign;
}
