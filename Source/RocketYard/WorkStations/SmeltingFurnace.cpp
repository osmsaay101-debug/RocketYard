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
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	const FVector MouthLocal(55.f, 0.f, 100.f);   // the fire light sits at the furnace mouth
	const FLinearColor HeatCold(1.0f, 0.22f, 0.04f);
	const FLinearColor HeatBand(1.0f, 0.50f, 0.12f);
	const FLinearColor HeatHot(1.0f, 0.86f, 0.62f);

	FLinearColor HeatColor(float Heat)
	{
		return Heat < 0.6f ? FLinearColor::LerpUsingHSV(HeatCold, HeatBand, FMath::Clamp(Heat / 0.6f, 0.f, 1.f))
		                   : FLinearColor::LerpUsingHSV(HeatBand, HeatHot, FMath::Clamp((Heat - 0.6f) / 0.4f, 0.f, 1.f));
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
	DOREPLIFETIME(ASmeltingFurnace, SmeltProgress);
	DOREPLIFETIME(ASmeltingFurnace, Heat);
	DOREPLIFETIME(ASmeltingFurnace, Bellows);
}

void ASmeltingFurnace::BeginPlay()
{
	Super::BeginPlay();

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
}

void ASmeltingFurnace::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* W = GetWorld())
	{
		W->GetTimerManager().ClearTimer(BellowsCheckTimer);
		W->GetTimerManager().ClearTimer(PourTimer);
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
	// then while nobody works the bellows, and move it if its spot got blocked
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
	if (Bellows->Pumper)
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

int32 ASmeltingFurnace::GetHeatZone() const
{
	if (Heat > HeatBandMax)
	{
		return 2;
	}
	return (Heat >= HeatBandMin && Heat <= HeatBandMax) ? 1 : 0;
}

float ASmeltingFurnace::GetFireLightIntensity() const
{
	return FireLight ? FireLight->Intensity : 0.f;
}

void ASmeltingFurnace::Debug_QueueOre(int32 Count)
{
	if (HasAuthority())
	{
		QueuedIronOre = FMath::Max(0, QueuedIronOre + Count);
	}
}

void ASmeltingFurnace::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (HasAuthority())
	{
		// The heat: the bellows blows it up, it sinks back to embers alone
		const bool bPumping = Bellows && Bellows->bPumping;
		if (bPumping)
		{
			Heat = FMath::Min(1.f, Heat + HeatRisePerSec * DeltaSeconds);
		}
		else if (Heat > IdleHeat)
		{
			Heat = FMath::Max(IdleHeat, Heat - HeatFallPerSec * DeltaSeconds);
		}
		else
		{
			Heat = FMath::Min(IdleHeat, Heat + HeatFallPerSec * DeltaSeconds);
		}

		const int32 Zone = GetHeatZone();
		if (QueuedIronOre > 0 && Zone == 1)
		{
			SmeltProgress += DeltaSeconds / FMath::Max(0.5f, SmeltDurationSec);
			if (SmeltProgress >= 1.f)
			{
				SmeltProgress = 0.f;
				QueuedIronOre -= 1;
				const int32 Old = ReadyMetalSupports;
				ReadyMetalSupports += 1;
				OnRep_ReadyMetal(Old); // the listen-server host gets no OnRep
			}
		}

		// Tell the one at the bellows when the fire changes (once per change, not every frame)
		ZoneMsgCooldown -= DeltaSeconds;
		if (Zone != LastZone)
		{
			const int32 Was = LastZone;
			LastZone = Zone;
			APC_PrisonerController* PC = (Bellows && Bellows->Pumper) ? Cast<APC_PrisonerController>(Bellows->Pumper->GetController()) : nullptr;
			if (PC && Was >= 0 && ZoneMsgCooldown <= 0.f)
			{
				ZoneMsgCooldown = 1.2f;
				if (Zone == 2)
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Ates COK SICAK! Kivilcim saciyor, demir erimiyor: korugu birak.")), ENotifySeverity::Warning);
				}
				else if (Zone == 1)
				{
					PC->Client_ShowStatusMessage(FText::FromString(QueuedIronOre > 0
						? TEXT("Ates kivaminda: demir eriyor. Bu sicaklikta tut!")
						: TEXT("Ates kivaminda. Ocaga demir cevheri at.")), ENotifySeverity::Success);
				}
				else if (Was == 1)
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Ates soguyor: korugu bas.")));
				}
			}
		}
	}

	if (URYTactileFX::ShowsCosmetics(this))
	{
		UpdateFireLook(DeltaSeconds);
	}
	else if (HasAuthority())
	{
		// nothing to draw here (dedicated server): idle embers need only a slow look
		const bool bIdle = !(Bellows && Bellows->bPumping) && QueuedIronOre <= 0 && FMath::IsNearlyEqual(Heat, IdleHeat, 0.001f);
		SetActorTickInterval(bIdle ? 0.25f : 0.f);
	}
}

void ASmeltingFurnace::UpdateFireLook(float DeltaSeconds)
{
	// Every machine draws the fire from the replicated Heat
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

	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const FVector Mouth = MouthLocation();
	const FVector Out = GetActorForwardVector();
	const int32 Zone = GetHeatZone();
	FxClock -= DeltaSeconds;
	RoarClock -= DeltaSeconds;
	EmberClock -= DeltaSeconds;
	if (Zone == 2 && FxClock <= 0.f)
	{
		FxClock = 0.22f;
		++LocalOverheatFx;
		FRYBurstParams P = FRYBurstParams::Sparks(7);
		P.Speed = 380.f;
		P.ConeDegrees = 55.f;
		URYTactileFX::Burst(this, Mouth, (Out + FVector(0.f, 0.f, 0.6f)).GetSafeNormal(), P, OverheatSparksNiagara);
		if (LocalOverheatFx % 3 == 1)
		{
			URYTactileFX::Burst(this, ChimneyTop(), FVector::UpVector, FRYBurstParams::Smoke(FLinearColor(0.16f, 0.15f, 0.14f), 6), ChimneySmokeNiagara);
			URYTactileFX::Burst(this, Mouth + FVector(0.f, 0.f, 25.f), (Out + FVector::UpVector).GetSafeNormal(), FRYBurstParams::Smoke(FLinearColor(0.2f, 0.19f, 0.18f), 4), ChimneySmokeNiagara);
		}
		if (LocalOverheatFx % 4 == 1)
		{
			URYTactileFX::Sound(this, OverheatHissSound, ERYProcSfx::Hiss, Mouth, 0.7f, 0.75f);
		}
	}
	else if (Zone == 1 && EmberClock <= 0.f)
	{
		EmberClock = 0.4f;
		URYTactileFX::Burst(this, Mouth, (Out * 0.4f + FVector::UpVector).GetSafeNormal(), FRYBurstParams::Embers(3));
	}
	if (Heat > 0.3f && RoarClock <= 0.f)
	{
		RoarClock = 1.1f;
		URYTactileFX::Sound(this, FireRoarSound, ERYProcSfx::Hiss, Mouth, 0.12f + 0.45f * Heat, 0.40f + 0.35f * Heat);
	}
}

void ASmeltingFurnace::OnRep_ReadyMetal(int32 OldValue)
{
	// G-15: a player who just joined gets the count with the furnace itself: that is no smelt finishing now
	if (!HasAuthority() && GetGameTimeSinceCreation() < 1.0f)
	{
		return;
	}
	if (ReadyMetalSupports > OldValue)
	{
		PlaySmeltDoneFx();
	}
	else if (ReadyMetalSupports == 0 && PourIngot)
	{
		PourIngot->SetVisibility(false); // the metal was taken: so was the bar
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

void ASmeltingFurnace::PlayPourFx()
{
	UWorld* W = GetWorld();
	if (!W || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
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
	if (W->LineTraceSingleByObjectType(Hit, Bar + FVector(0.f, 0.f, 40.f), Bar - FVector(0.f, 0.f, 400.f), Obj, Q))
	{
		Bar = Hit.ImpactPoint;
	}
	else
	{
		Bar.Z = GetActorLocation().Z;
	}
	auto MakePart = [this](const TCHAR* Name, UStaticMesh* Mesh) -> UStaticMeshComponent*
	{
		UStaticMeshComponent* M = NewObject<UStaticMeshComponent>(this, MakeUniqueObjectName(this, UStaticMeshComponent::StaticClass(), Name));
		if (!M)
		{
			return nullptr;
		}
		M->SetupAttachment(GetRootComponent());
		M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		M->SetCastShadow(false);
		M->SetStaticMesh(Mesh);
		M->RegisterComponent();
		return M;
	};
	static UStaticMesh* Cylinder = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (!PourStream)
	{
		PourStream = MakePart(TEXT("PourStream"), Cylinder);
		PourStreamMID = URYTactileFX::Paint(PourStream, FLinearColor(1.f, 0.55f, 0.12f), 6.f);
	}
	if (!PourIngot)
	{
		PourIngot = MakePart(TEXT("PourIngot"), MoltenIngotMesh ? MoltenIngotMesh.Get() : Cube);
		// an art bar keeps its own look; the glow is laid over it only for the engine cube
		PourIngotMID = MoltenIngotMesh ? nullptr : URYTactileFX::Paint(PourIngot, FLinearColor(1.f, 0.5f, 0.1f), 4.f);
	}
	if (!PourStream || !PourIngot)
	{
		return;
	}
	// the stream: from the mouth's lip down to the bar (a 100 cm engine cylinder stretched along Z)
	const FVector Lip = Mouth + Fwd * 10.f - FVector(0.f, 0.f, 6.f);
	const FVector Top = Bar + FVector(0.f, 0.f, 4.f);
	const FVector Mid = (Lip + Top) * 0.5f;
	const float Len = FMath::Max(FVector::Dist(Lip, Top), 5.f);
	PourStream->SetWorldLocationAndRotation(Mid, FRotationMatrix::MakeFromZ((Lip - Top).GetSafeNormal()).Rotator());
	PourStream->SetWorldScale3D(FVector(0.05f, 0.05f, Len / 100.f));
	PourStream->SetVisibility(true);
	PourIngot->SetWorldLocationAndRotation(Bar + FVector(0.f, 0.f, 2.5f), Fwd.Rotation());
	PourIngot->SetWorldScale3D(MoltenIngotMesh ? FVector(1.f) : FVector(0.22f, 0.1f, 0.05f));
	PourIngot->SetVisibility(true);
	URYTactileFX::Burst(this, Top, FVector::UpVector, FRYBurstParams::Steam(8));
	URYTactileFX::Burst(this, Top, FVector::UpVector, FRYBurstParams::Embers(6));
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Sizzle, Top, 0.8f, 0.85f);
	URYTactileFX::Flash(this, Top + FVector(0.f, 0.f, 10.f), FLinearColor(1.f, 0.55f, 0.15f), 1600.f, 220.f, 1.2f, 0.25f);
	++LocalPoursShown;
	LocalIngotGlow = 1.f;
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
	LocalIngotGlow = 1.f - Cool;
	if (PourIngotMID)
	{
		const FLinearColor Hot(1.f, 0.62f, 0.2f), Red(0.75f, 0.12f, 0.03f), Cold(0.16f, 0.16f, 0.17f);
		const FLinearColor Col = Cool < 0.5f ? FMath::Lerp(Hot, Red, Cool * 2.f) : FMath::Lerp(Red, Cold, (Cool - 0.5f) * 2.f);
		PourIngotMID->SetVectorParameterValue(TEXT("Color"), Col);
		PourIngotMID->SetScalarParameterValue(TEXT("Glow"), FMath::Lerp(4.f, 0.15f, Cool));
	}
	// set: the dark bar stays on the ground until the metal is collected ([E] at the furnace)
	if (Cool >= 1.f)
	{
		W->GetTimerManager().ClearTimer(PourTimer);
	}
}

void ASmeltingFurnace::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	if (!Stash)
	{
		return;
	}
	// G-15 (server): who - an upright prisoner; how far - 350 cm by the server's measure; how often - once per 0.25 s each
	if (Prisoner->IsTased() || !GetWorld() || FVector::Dist(Prisoner->GetActorLocation(), GetActorLocation()) > 350.f)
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

	// 1) If smelted MetalSupports are ready, collect all of them first!
	if (ReadyMetalSupports > 0)
	{
		const int32 Taken = ReadyMetalSupports;
		ReadyMetalSupports = 0;
		if (PourIngot)
		{
			PourIngot->SetVisibility(false); // the host gets no OnRep
		}

		FInventoryItemData MetalItem;
		MetalItem.ItemId = FName(TEXT("MetalSupport"));
		MetalItem.DisplayName = FText::FromString(TEXT("Metal Destek"));
		MetalItem.Category = EItemCategory::LegalQuota;
		MetalItem.BaseValue = 55;
		MetalItem.QuotaValue = 0;
		MetalItem.Quantity = Taken;
		Stash->AddLegalItem(MetalItem);

		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("Tas Ocagindan +%d METAL DESTEK alindi! (Maden iskeletinde kullan)"), Taken)), ENotifySeverity::Success);
		}
		return;
	}

	// 2) Otherwise consume 1 IronOre from LegalBasket and queue smelting
	const bool bConsumedOre = Stash->TryConsumeItem(false, FName(TEXT("IronOre")), 1);

	if (bConsumedOre)
	{
		QueuedIronOre += 1;
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("Demir Cevheri Tas Ocagina atildi! (Kuyruk: %d) Yandaki KORUGU calistir: ates kivamina gelince erir."), QueuedIronOre)));
		}
	}
	else if (PC)
	{
		if (QueuedIronOre > 0)
		{
			const int32 Zone = GetHeatZone();
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("Demir %%%d eridi. %s"), FMath::RoundToInt(SmeltProgress * 100.f),
				Zone == 1 ? TEXT("Ates kivaminda, eriyor...") : (Zone == 2 ? TEXT("Ates cok sicak, erimiyor!") : TEXT("Ates soguk: yandaki korugu bas!")))));
		}
		else
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Eritmek icin DEMIR CEVHERI lazim! Magara 2. odadan demir kaz.")), ENotifySeverity::Warning);
		}
	}
}

FText ASmeltingFurnace::GetInteractPrompt_Implementation() const
{
	if (ReadyMetalSupports > 0)
	{
		return FText::FromString(FString::Printf(TEXT("[E] Metal Destek Al (%d Hazir)"), ReadyMetalSupports));
	}
	const int32 Zone = GetHeatZone();
	const TCHAR* Fire = Zone == 1 ? TEXT("Ates: kivaminda") : (Zone == 2 ? TEXT("Ates: COK SICAK") : TEXT("Ates: soguk, koruk bas"));
	if (QueuedIronOre > 0)
	{
		return FText::FromString(FString::Printf(TEXT("[E] Demir Ekle (Eritiliyor: %%%d | Kuyruk: %d | %s)"), FMath::RoundToInt(SmeltProgress * 100.f), QueuedIronOre, Fire));
	}
	return FText::FromString(FString::Printf(TEXT("[E] Tas Ocagi: Demir Cevheri Erit (1 Demir -> 1 Metal Destek | %s)"), Fire));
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

void ASmeltingBellows::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	// G-15: the bellows going away ends its worker's hands-on session, so nobody stays stuck at a missing station
	if (HasAuthority() && IsValid(Pumper))
	{
		APawn* Was = Pumper;
		Pumper = nullptr;
		bPumping = false;
		if (URYTactileComponent* T = URYTactileComponent::FindFor(Was); T && T->IsWorkingAt(this))
		{
			T->ServerEndSession(ERYTactileEndReason::Interrupted);
		}
	}
	Super::EndPlay(EndPlayReason);
}

void ASmeltingBellows::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASmeltingBellows, bPumping);
	DOREPLIFETIME(ASmeltingBellows, Pumper);
	DOREPLIFETIME(ASmeltingBellows, Furnace);
}

void ASmeltingBellows::Interact_Implementation(AController* Interactor)
{
	// Who: a prisoner in reach, one at a time; how often: one try per 0.3 s per player
	if (!HasAuthority() || !Interactor)
	{
		return;
	}
	APawn* P = Interactor->GetPawn();
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!P || !Furnace || !GetWorld())
	{
		return;
	}
	if (const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(P); Prisoner && Prisoner->IsTased())
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (LastUse.Num() > 16)
	{
		for (auto It = LastUse.CreateIterator(); It; ++It)
		{
			if (!It->Key.IsValid()) { It.RemoveCurrent(); }
		}
	}
	double& Last = LastUse.FindOrAdd(Interactor);
	if (Now - Last < 0.3)
	{
		return;
	}
	Last = Now;
	if (FVector::Dist(P->GetActorLocation(), GetActorLocation()) > TactileRange())
	{
		return;
	}
	// a worker who left without the session ending (disconnected, a new pawn) frees the bellows
	if (Pumper && (!IsValid(Pumper) || !Pumper->GetController()))
	{
		Pumper = nullptr;
		bPumping = false;
	}
	if (Pumper == P)
	{
		const URYTactileComponent* Mine = URYTactileComponent::FindFor(Interactor);
		if (Mine && Mine->IsWorkingAt(this))
		{
			return; // already pumping
		}
		Pumper = nullptr; // the record outlived the session: start again below
	}
	if (Pumper && Pumper != P)
	{
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Korugu baska biri calistiriyor.")), ENotifySeverity::Warning);
		}
		return;
	}
	if (URYTactileComponent* T = URYTactileComponent::FindFor(Interactor))
	{
		if (T->ServerBeginSession(this))
		{
			Pumper = P;
			ForceNetUpdate();
		}
	}
}

FText ASmeltingBellows::GetInteractPrompt_Implementation() const
{
	if (Pumper)
	{
		return FText::FromString(TEXT("Koruk (biri calistiriyor)"));
	}
	return FText::FromString(TEXT("[E] Korugu Calistir (ocagin atesini harla)"));
}

FText ASmeltingBellows::TactileHint() const
{
	return FText::FromString(TEXT("[Sol Tik basili tut] Korugu bas: ates harlanir  |  Isik turuncu = kivaminda, beyaz = cok sicak  |  [E] Birak"));
}

bool ASmeltingBellows::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const ASmeltingFurnace* F = Furnace.Get();
	const UWorld* World = GetWorld();
	if (!F || !World)
	{
		return false;
	}
	const double Now = World->GetTimeSeconds();
	if (HudReadyMetal < 0 || F->ReadyMetalSupports < HudReadyMetal)
	{
		HudReadyMetal = F->ReadyMetalSupports; // first look, or the metal was taken
	}
	if (F->ReadyMetalSupports > HudReadyMetal)
	{
		HudReadyMetal = F->ReadyMetalSupports;
		HudMetalTime = Now;
	}
	const float Heat = FMath::Clamp(F->Heat, 0.f, 1.f);
	const int32 Zone = F->GetHeatZone();
	const bool bOre = F->QueuedIronOre > 0;
	const bool bNearTooHot = Zone == 1 && bPumping && Heat > F->HeatBandMax - 0.07f;

	Out.Title = INVTEXT("OCAK");
	Out.Meters.Reserve(2);
	Out.Controls.Reserve(2);
	Out.Subtitle = bOre ? FText::FromString(FString::Printf(TEXT("Kuyrukta %d demir cevheri"), F->QueuedIronOre)) : INVTEXT("Ocakta cevher yok");
	Out.Progress = bOre ? FMath::Clamp(F->SmeltProgress, 0.f, 1.f) : -1.f;
	if (bOre)
	{
		Out.ProgressText = FText::FromString(FString::Printf(TEXT("Eriyor %d%%"), FMath::RoundToInt(Out.Progress * 100.f)));
	}

	FRYTactileHudMeter& HeatMeter = Out.Meters.AddDefaulted_GetRef();
	HeatMeter.Label = INVTEXT("ISI");
	HeatMeter.Value = Heat;
	HeatMeter.ZoneMin = F->HeatBandMin;
	HeatMeter.ZoneMax = F->HeatBandMax;
	HeatMeter.Tone = Zone == 2 ? ERYTactileHudTone::Bad : (Zone == 1 ? (bNearTooHot ? ERYTactileHudTone::Warn : ERYTactileHudTone::Good) : ERYTactileHudTone::Neutral);
	HeatMeter.ValueText = Zone == 2 ? INVTEXT("COK SICAK") : (Zone == 1 ? INVTEXT("KIVAMINDA") : INVTEXT("SOGUK"));
	if (bOre)
	{
		FRYTactileHudMeter& Smelt = Out.Meters.AddDefaulted_GetRef();
		Smelt.Label = INVTEXT("ERIME");
		Smelt.Value = FMath::Clamp(F->SmeltProgress, 0.f, 1.f);
		Smelt.Tone = Zone == 1 ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
		Smelt.ValueText = FText::FromString(FString::Printf(TEXT("%d%%"), FMath::RoundToInt(Smelt.Value * 100.f)));
	}

	auto SetStatus = [&Out](const FText& S, ERYTactileHudTone Tone)
	{
		Out.Status = S;
		Out.StatusTone = Tone;
	};
	if (Now - HudMetalTime < 1.5)
	{
		SetStatus(INVTEXT("Metal hazir!"), ERYTactileHudTone::Good);
	}
	else if (Zone == 2)
	{
		SetStatus(INVTEXT("Cok sicak! Birak, sogusun"), ERYTactileHudTone::Bad);
	}
	else if (bNearTooHot)
	{
		SetStatus(INVTEXT("Dikkat: cok isiniyor!"), ERYTactileHudTone::Warn);
	}
	else if (!bOre)
	{
		SetStatus(F->ReadyMetalSupports > 0 ? INVTEXT("Metal hazir - ocaktan al") : INVTEXT("Ocaga demir cevheri koy"),
			F->ReadyMetalSupports > 0 ? ERYTactileHudTone::Good : ERYTactileHudTone::Warn);
	}
	else if (Zone == 1)
	{
		SetStatus(INVTEXT("Kivaminda - eriyor!"), ERYTactileHudTone::Good);
	}
	else
	{
		SetStatus(INVTEXT("Ates soguk - korugu bas!"), ERYTactileHudTone::Warn);
	}
	Out.Controls.Emplace(INVTEXT("LMB"), INVTEXT("Basili tut: korugu bas"), Zone == 0);
	Out.Controls.Emplace(INVTEXT("E"), INVTEXT("Birak"), false);
	return true;
}

void ASmeltingBellows::TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	// The held button is read each server tick (IsPrimaryHeld); presses need nothing more
}

void ASmeltingBellows::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	// the worker's session ended, or its pawn is gone or unpossessed (a disconnect ends the session without a pawn)
	if (!IsValid(Pumper) || !PC || PC->GetPawn() == Pumper || PC->GetPawn() == nullptr || Pumper->GetController() == PC || !Pumper->GetController())
	{
		Pumper = nullptr;
		bPumping = false;
		ForceNetUpdate();
	}
}

void ASmeltingBellows::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	// G-18: the HUD starts from the furnace as it is now (a bar made while away is no fresh "ready")
	const ASmeltingFurnace* F = Furnace.Get();
	HudReadyMetal = F ? F->ReadyMetalSupports : -1;
	HudMetalTime = -100.0;
}

void ASmeltingBellows::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	// the worker's own hands shake a little with each stroke
	if (bPumping && Prisoner)
	{
		if (URYTactileComponent* T = URYTactileComponent::FindFor(Prisoner))
		{
			T->LocalSetPropJiggle(0.4f + 0.4f * FMath::Abs(FMath::Sin(StrokePhase)));
		}
	}
}

void ASmeltingBellows::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (HasAuthority())
	{
		bool bNow = false;
		if (Pumper)
		{
			URYTactileComponent* T = IsValid(Pumper) ? URYTactileComponent::FindFor(Pumper) : nullptr;
			if (!T || !T->IsWorkingAt(this))
			{
				Pumper = nullptr;
			}
			else
			{
				bNow = T->IsPrimaryHeld();
			}
		}
		if (bNow)
		{
			ServerPumpSeconds += DeltaSeconds;
		}
		if (bNow != bPumping)
		{
			bPumping = bNow;
			ForceNetUpdate();
		}
	}

	// Every machine: the boards open and close while pumping, a whoosh and a puff at the nozzle on each squeeze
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
		if (Furnace)
		{
			FRYBurstParams E = FRYBurstParams::Embers(4);
			URYTactileFX::Burst(this, Furnace->GetActorTransform().TransformPosition(FVector(55.f, 0.f, 100.f)), FVector::UpVector, E);
		}
	}
	LastStrokeSign = Sign;
}
