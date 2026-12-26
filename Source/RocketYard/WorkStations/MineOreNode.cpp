#include "WorkStations/MineOreNode.h"
#include "WorkStations/RYRockChips.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerWatch.h"
#include "Player/ItemPickupActor.h"
#include "Tactile/RYTactileFX.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr int32 VeinShardCount = 3;
	constexpr float VeinVisibleRange = 3500.f; // the pulse only runs for a viewer this close
}

AMineOreNode::AMineOreNode()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	// G-15: ticks only on machines that show things, to pulse the vein's glow (never on a dedicated server)
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	PrimaryActorTick.TickInterval = 0.05f;

	OreMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("OreMesh"));
	OreMesh->SetCollisionProfileName(TEXT("BlockAll"));
	RootComponent = OreMesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> IronNodeMesh(TEXT("/Game/Art/MineElevator/SM_MineOreNode_Iron.SM_MineOreNode_Iron"));
	if (IronNodeMesh.Succeeded())
	{
		OreMesh->SetStaticMesh(IronNodeMesh.Object);
	}

	static ConstructorHelpers::FObjectFinder<USoundBase> HitSfx(TEXT("/Game/Audio/Environment/SC_Mine_PickHit.SC_Mine_PickHit"));
	if (HitSfx.Succeeded()) { PickHitSound = HitSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> BreakSfx(TEXT("/Game/Audio/Environment/SC_Mine_RockBreak.SC_Mine_RockBreak"));
	if (BreakSfx.Succeeded()) { RockBreakSound = BreakSfx.Object; }
}

void AMineOreNode::BeginPlay()
{
	Super::BeginPlay();

	if (HasAuthority())
	{
		// G-15: only the server starts the count; a client that comes in late keeps the replicated damage
		CurrentHits = MaxHits;
		// G-15: the vein's seed (the spots follow from it on every machine)
		VeinSeed = FMath::RandRange(1, 0x3FFFFFFF);
		VeinSpotIndex = 0;
		if (AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
		{
			GS->OnPhaseChanged.AddDynamic(this, &AMineOreNode::HandlePhaseChanged);
		}
	}
	RefreshVisuals();
}

void AMineOreNode::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (HasAuthority())
	{
		if (AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
		{
			GS->OnPhaseChanged.RemoveDynamic(this, &AMineOreNode::HandlePhaseChanged);
		}
	}
	Super::EndPlay(EndPlayReason);
}

void AMineOreNode::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMineOreNode, CurrentHits);
	DOREPLIFETIME(AMineOreNode, bIsDepleted);
	DOREPLIFETIME(AMineOreNode, VeinSeed);
	DOREPLIFETIME(AMineOreNode, VeinSpotIndex);
}

void AMineOreNode::HandlePhaseChanged(EDayPhase NewPhase)
{
	if (HasAuthority() && NewPhase == EDayPhase::Day && bIsDepleted)
	{
		bIsDepleted = false;
		CurrentHits = MaxHits;
		ServerStrongHits = ServerNormalHits = 0;
		StrongStreak = 0;
		++VeinSpotIndex; // a fresh ore, a fresh vein spot
		RefreshVisuals();
	}
}

void AMineOreNode::OnRep_NodeState()
{
	RefreshVisuals();
}

void AMineOreNode::OnRep_Vein()
{
	UpdateVeinVisual();
}

void AMineOreNode::RefreshVisuals()
{
	if (!OreMesh)
	{
		return;
	}
	if (!bSavedOreScale)
	{
		SavedOreScale = OreMesh->GetRelativeScale3D();
		bSavedOreScale = true;
	}
	// G-15: the vein pulse ticks only where it is drawn, and not on a spent rock
	SetActorTickEnabled(URYTactileFX::ShowsCosmetics(this) && !bIsDepleted && !ADailyCave::IsAboveMine(this));

	if (bIsDepleted)
	{
		OreMesh->SetVisibility(false, true);
		OreMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	else
	{
		OreMesh->SetVisibility(true, true);
		OreMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		const float Ratio = (MaxHits > 0) ? (static_cast<float>(CurrentHits) / static_cast<float>(MaxHits)) : 1.f;
		const float VisualScale = FMath::Lerp(0.48f, 1.0f, FMath::Clamp(Ratio, 0.f, 1.f));
		OreMesh->SetRelativeScale3D(SavedOreScale * VisualScale);
	}
	UpdateVeinVisual();
}

// ---------------------------------------------------------------------------------------------------------------
// G-15: the vein spot
// ---------------------------------------------------------------------------------------------------------------

void AMineOreNode::EnsureVeinSpot() const
{
	const int64 Key = (static_cast<int64>(VeinSeed) << 20) ^ static_cast<int64>(VeinSpotIndex);
	if (Key == VeinKey || !OreMesh)
	{
		return;
	}
	// a spent (collision off) rock gives only a rough guess: worked out again once the rock is back
	VeinKey = OreMesh->GetCollisionEnabled() != ECollisionEnabled::NoCollision ? Key : -1;

	const FTransform& Xf = OreMesh->GetComponentTransform();
	// the full-size rock (scale 1, RefreshVisuals sets the scale): the open-air check is made there, so it gives the
	// same answer whatever size this machine shows the rock at
	FTransform Xf1 = Xf;
	const FVector RelNow = OreMesh->GetRelativeScale3D().ComponentMax(FVector(0.01f));
	Xf1.SetScale3D(Xf.GetScale3D() * (bSavedOreScale ? SavedOreScale / RelNow : FVector(1.f) / RelNow));
	const FBoxSphereBounds B = OreMesh->CalcBounds(Xf);
	const FVector Center = B.Origin;
	const float Radius = FMath::Max(20.f, B.SphereRadius);
	const UWorld* World = GetWorld();

	// The same stream on every machine: up to 8 candidates on the upper part of the rock, the first one that faces
	// open air (not a cave wall) wins. World geometry is the same everywhere, so the pick is the same everywhere.
	// unsigned arithmetic: wraps the same way on every machine (a signed overflow is undefined)
	const uint32 RngSeed = static_cast<uint32>(VeinSeed) * 7919u + static_cast<uint32>(VeinSpotIndex) * 104729u + 17u;
	FRandomStream Rng(static_cast<int32>(RngSeed));
	bool bFound = false;
	FVector FallbackLoc = Center, FallbackNormal = FVector::UpVector;
	for (int32 Try = 0; Try < 8 && !bFound; ++Try)
	{
		const float Yaw = Rng.FRandRange(0.f, 360.f);
		const float Elev = Rng.FRandRange(8.f, 50.f);
		const FVector Dir = FRotator(Elev, Yaw, 0.f).Vector();
		FVector P = Center + Dir * Radius * 0.7f;
		FVector N = Dir;
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(OreVeinSpot), true);
		if (OreMesh->GetCollisionEnabled() != ECollisionEnabled::NoCollision
			&& OreMesh->LineTraceComponent(Hit, Center + Dir * (Radius * 2.f + 30.f), Center, Params))
		{
			P = Hit.ImpactPoint;
			N = Hit.ImpactNormal.GetSafeNormal();
			if (FVector::DotProduct(N, Dir) < 0.2f)
			{
				N = Dir;
			}
		}
		if (Try == 0)
		{
			FallbackLoc = P;
			FallbackNormal = N;
		}
		bool bOpen = true;
		if (World)
		{
			FHitResult Block;
			FCollisionQueryParams WallParams(SCENE_QUERY_STAT(OreVeinOpen), false, this);
			FCollisionObjectQueryParams Obj;
			Obj.AddObjectTypesToQuery(ECC_WorldStatic);
			const FVector P1 = Xf1.TransformPosition(Xf.InverseTransformPosition(P));
			bOpen = !World->LineTraceSingleByObjectType(Block, P1 + N * 3.f, P1 + N * 75.f, Obj, WallParams);
		}
		if (bOpen)
		{
			FallbackLoc = P;
			FallbackNormal = N;
			bFound = true;
		}
	}
	VeinLocal = Xf.InverseTransformPosition(FallbackLoc);
	VeinLocalNormal = Xf.InverseTransformVectorNoScale(FallbackNormal).GetSafeNormal();
}

void AMineOreNode::Debug_SetVeinSeed(int32 Seed)
{
	if (!HasAuthority() || Seed <= 0)
	{
		return;
	}
	VeinSeed = Seed;
	VeinSpotIndex = 0;
	VeinKey = -1;
	UpdateVeinVisual();
	ForceNetUpdate();
}

FVector AMineOreNode::GetVeinSpotWorld() const
{
	EnsureVeinSpot();
	return OreMesh ? OreMesh->GetComponentTransform().TransformPosition(VeinLocal) : GetActorLocation();
}

FVector AMineOreNode::GetVeinSpotNormal() const
{
	EnsureVeinSpot();
	return OreMesh ? OreMesh->GetComponentTransform().TransformVectorNoScale(VeinLocalNormal).GetSafeNormal() : FVector::UpVector;
}

void AMineOreNode::UpdateVeinVisual()
{
	if (!URYTactileFX::ShowsCosmetics(this) || !OreMesh || ADailyCave::IsAboveMine(this))
	{
		return; // G-174: no glowing vein on a rock that cannot be broken
	}
	UStaticMesh* Mesh = VeinSpotMesh ? VeinSpotMesh.Get() : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	const int32 Want = VeinSpotMesh ? 1 : VeinShardCount;
	while (VeinMarks.Num() < Want && Mesh)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("VeinMark%d"), VeinMarks.Num()));
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(false);
		C->SetupAttachment(OreMesh);
		C->RegisterComponent();
		C->SetUsingAbsoluteLocation(true);
		C->SetUsingAbsoluteRotation(true);
		C->SetUsingAbsoluteScale(true);
		VeinMarks.Add(C);
		// an art vein piece keeps its own material (a dynamic copy, so a "Glow" parameter in it still pulses)
		VeinMids.Add(VeinSpotMesh ? C->CreateAndSetMaterialInstanceDynamic(0) : URYTactileFX::Paint(C, VeinColor, 3.f));
	}
	const bool bShow = !bIsDepleted && VeinSeed != 0;
	const FVector At = GetVeinSpotWorld();
	const FVector N = GetVeinSpotNormal();
	FVector Up = FMath::Abs(N.Z) > 0.9f ? FVector::ForwardVector : FVector::UpVector;
	const FQuat Base = FRotationMatrix::MakeFromXZ(N, Up).ToQuat();
	// a small star of glowing shards lying on the rock, about the size of the strong-hit circle
	const float Size = VeinHitRadius * 1.7f;
	for (int32 i = 0; i < VeinMarks.Num(); ++i)
	{
		UStaticMeshComponent* C = VeinMarks[i];
		if (!C)
		{
			continue;
		}
		C->SetVisibility(bShow);
		if (!bShow)
		{
			continue;
		}
		if (VeinSpotMesh)
		{
			C->SetWorldLocationAndRotation(At + N * 0.5f, Base);
			C->SetWorldScale3D(FVector(VeinHitRadius / 14.f)); // made for the default 14 cm strong-hit circle
			continue;
		}
		// a jagged vein: a long glowing slash, a branch off its end and a short spur (like a lit crack in the ore)
		static const struct { float Along, Up, Len, Thick, Roll; } Parts[VeinShardCount] = {
			{0.f, 0.f, 1.f, 2.6f, 18.f}, {0.32f, 0.12f, 0.55f, 1.8f, -32.f}, {-0.3f, -0.1f, 0.42f, 1.5f, 64.f}};
		const auto& Pt = Parts[i % VeinShardCount];
		const float Spin = 40.f * (VeinSpotIndex % 4);
		const FQuat Face = Base * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(Spin));
		const FVector Right = Face.GetAxisY();
		const FVector UpOn = Face.GetAxisZ();
		const FQuat Rot = Face * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(Pt.Roll));
		C->SetWorldLocationAndRotation(At + Right * (Pt.Along * Size * 0.5f) + UpOn * (Pt.Up * Size * 0.5f) + N * 0.6f, Rot);
		C->SetWorldScale3D(FVector(0.015f, Size * Pt.Len / 100.f, Pt.Thick / 100.f));
	}
}

void AMineOreNode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bIsDepleted || VeinMids.Num() == 0)
	{
		return;
	}
	// only pulse for a viewer close enough to see it
	const UWorld* World = GetWorld();
	const APlayerController* LocalPC = World ? World->GetFirstPlayerController() : nullptr;
	if (LocalPC && LocalPC->PlayerCameraManager
		&& FVector::DistSquared(LocalPC->PlayerCameraManager->GetCameraLocation(), GetActorLocation()) > FMath::Square(VeinVisibleRange))
	{
		return;
	}
	VeinFlash = FMath::Max(0.f, VeinFlash - DeltaSeconds * 2.5f);
	const float T = World ? World->GetTimeSeconds() : 0.f;
	const float Pulse = 0.5f + 0.5f * FMath::Sin(T * 5.5f + VeinSeed % 7);
	const float Glow = 1.6f + 3.4f * Pulse + 20.f * VeinFlash;
	for (UMaterialInstanceDynamic* M : VeinMids)
	{
		if (M)
		{
			M->SetScalarParameterValue(TEXT("Glow"), Glow);
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------

void AMineOreNode::ApplyPickaxeHit(ACH_Prisoner* Miner, const FVector& HitLocation)
{
	// Who: the server only (BlueprintAuthorityOnly), for an upright prisoner. How far: the only gameplay caller, the
	// swing, already hits from the server's own camera trace (range-limited); tests call this straight with a hit point.
	if (!HasAuthority() || bIsDepleted || !IsValid(Miner) || Miner->IsTased())
	{
		return;
	}

	// G-15: the server judges the blow with its own hit point (the swing trace) against the lit vein spot
	const FVector Spot = GetVeinSpotWorld();
	const FVector SpotN = GetVeinSpotNormal();
	// measured along the rock face (the swing trace meets the simple collision, the mark lies on the drawn rock)
	auto OnSpot = [&](const FVector& P)
	{
		const FVector D = P - Spot;
		const float Depth = FVector::DotProduct(D, SpotN);
		return (D - SpotN * Depth).Size() <= VeinHitRadius && FMath::Abs(Depth) <= 30.f;
	};
	bool bStrong = OnSpot(HitLocation);
	if (!bStrong && OreMesh)
	{
		// G-15 fix: the swing meets the rock's simple collision, which stands up to ~25 cm proud of the drawn rock. Seen at
		// an angle (a spot on the top, a low eye) that gap moves the hit point sideways along the view, up to ~60 cm off the
		// lit spot the player aimed at. Follow the same view ray (the swing's own direction) on to the drawn surface the
		// player sees and judge there. Only a front face counts, so a point inside the rock never finds the spot.
		const FVector Ray = Miner->GetControlRotation().Vector();
		FHitResult Drawn;
		FCollisionQueryParams DrawnParams(SCENE_QUERY_STAT(OreVeinDrawn), true);
		if (OreMesh->LineTraceComponent(Drawn, HitLocation - Ray * 5.f, HitLocation + Ray * 80.f, DrawnParams)
			&& FVector::DotProduct(Drawn.ImpactNormal, Ray) < 0.f)
		{
			bStrong = OnSpot(Drawn.ImpactPoint);
		}
	}
	const int32 Damage = bStrong ? FMath::Max(1, StrongHitDamage) : 1;
	FVector FxNormal = bStrong ? SpotN : (HitLocation - (OreMesh ? OreMesh->Bounds.Origin : GetActorLocation())).GetSafeNormal();
	if (FxNormal.IsNearlyZero())
	{
		FxNormal = FVector::UpVector;
	}
	if (bStrong)
	{
		++ServerStrongHits;
		StrongStreak = FMath::Min(StrongStreak + 1, 8);
		++VeinSpotIndex; // the vein spot moves after a strong hit
	}
	else
	{
		++ServerNormalHits;
		StrongStreak = 0;
	}

	CurrentHits = FMath::Max(0, CurrentHits - Damage);
	UCOMP_PrisonerWatch::MakeNoise(this, Miner, HitLocation, bStrong ? ERYNoise::MineHit : ERYNoise::MineMiss); // G-157
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController());
	// F5-06 co-op (server): someone else is mining this ore wall too -> one more legal ore at the end
	AController* CoopPartner = nullptr;
	const bool bCoop = URYWorkCoopSubsystem::NoteAndCheck(this, Miner->GetController(), EWorkJobType::Mining, GetActorLocation(),
		URYWorkCoopSubsystem::CoopRadius(EWorkJobType::Mining), URYWorkCoopSubsystem::CoopWindow(EWorkJobType::Mining), &CoopPartner);

	if (CurrentHits > 0)
	{
		RefreshVisuals();
		ForceNetUpdate();
		Multicast_PlayHitFX(HitLocation, FxNormal, bStrong ? 1 : 0, static_cast<uint8>(StrongStreak), Miner);
		if (PC)
		{
			PC->Client_ShowWorkProgress(FText::FromString(FString::Printf(
				TEXT("%s %d / %d%s"), *OreDisplayName.ToString(), MaxHits - CurrentHits, MaxHits,
				bStrong ? TEXT("  GÜÇLÜ VURUŞ! (damar)") : TEXT("  (parlayan damara vur = 2x)"))),
				MaxHits > 0 ? static_cast<float>(MaxHits - CurrentHits) / MaxHits : 0.f);
		}
		return;
	}

	// 5th hit: shatter and physically drop raw Ore pickup(s) onto the cave floor!
	bIsDepleted = true;
	UCOMP_PrisonerWatch::HonestWork(Miner); // G-157
	RefreshVisuals();
	ForceNetUpdate();
	Multicast_PlayHitFX(HitLocation, FxNormal, 2, static_cast<uint8>(StrongStreak), Miner);

	if (bIsContrabandOre && PC)
	{
		FInventoryItemData DropData;
		DropData.ItemId = OreItemId;
		DropData.DisplayName = OreDisplayName;
		DropData.Category = EItemCategory::Contraband;
		DropData.BaseValue = OreBaseValue;
		DropData.QuotaValue = 1;
		DropData.Quantity = FMath::Max(1, DropQuantity);
		LastDropQuantity = DropData.Quantity;
		PC->OfferContrabandFind(DropData, this);
		return;
	}

	if (UWorld* World = GetWorld())
	{
		FInventoryItemData DropData;
		DropData.ItemId = OreItemId;
		DropData.DisplayName = OreDisplayName;
		DropData.Category = bIsContrabandOre ? EItemCategory::Contraband : EItemCategory::LegalQuota;
		DropData.BaseValue = OreBaseValue;
		// contraband with nobody to offer it to (the miner left before the blow landed) still counts as contraband
		DropData.QuotaValue = 1;
		DropData.Quantity = FMath::Max(1, DropQuantity);
		if (bCoop && !bIsContrabandOre)
		{
			DropData.Quantity += 1;
		}
		LastDropQuantity = DropData.Quantity;

		const FVector SpawnLoc = GetActorLocation() + FVector(0.f, 0.f, 55.f);
		const FVector TossDir = (Miner->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
		const FVector TossVel = TossDir * 130.f + FVector(0.f, 0.f, 160.f);

		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		if (AItemPickupActor* Pickup = World->SpawnActor<AItemPickupActor>(AItemPickupActor::StaticClass(), SpawnLoc, FRotator::ZeroRotator, Params))
		{
			Pickup->InitDroppedItem(DropData, bIsContrabandOre, TossVel);
		}
	}

	if (PC)
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
			TEXT("%s kırıldı! Yere x%d cevher düştü ([E] ile topla, Taş Ocağında erit!)"), *OreDisplayName.ToString(), LastDropQuantity)
			+ (bCoop && !bIsContrabandOre ? URYWorkCoopSubsystem::CoopSuffix(1, CoopPartner) : FString())), ENotifySeverity::Success);
	}
}

void AMineOreNode::Multicast_PlayHitFX_Implementation(FVector_NetQuantize HitLocation, FVector_NetQuantizeNormal Normal, uint8 Kind, uint8 Streak, ACH_Prisoner* Miner)
{
	if (!GetWorld())
	{
		return;
	}
	LastHitFXTime = GetWorld()->GetTimeSeconds();
	PlayHitFxNow(HitLocation, Normal, Kind, Streak, Miner);
}

void AMineOreNode::PlayHitFxNow(FVector Loc, FVector Normal, uint8 Kind, uint8 Streak, ACH_Prisoner* Miner)
{
	const bool bMine = Miner && Miner->IsLocallyControlled();
	if (UCOMP_PrisonerTools* Tools = bMine ? Miner->GetToolsComponent() : nullptr)
	{
		Tools->NoteLocalToolHit(this, Kind, Streak); // G-18: the miner's HUD
	}
	if (Kind == 1)
	{
		++LocalStrongFx;
	}
	else
	{
		++LocalNormalFx;
	}
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const FLinearColor OreChip(0.30f, 0.25f, 0.22f);
	switch (Kind)
	{
	case 1: // strong: on the vein. Sparks, bigger chips, a flash, a rising ring, hit-stop and a kick for the miner
		VeinFlash = 1.f;
		ARYRockChips::Spawn(this, Loc, OreMesh ? OreMesh->GetMaterial(0) : nullptr, 10);
		URYTactileFX::Burst(this, Loc, Normal, FRYBurstParams::Sparks(12), StrongHitNiagara);
		URYTactileFX::Burst(this, Loc, Normal, FRYBurstParams::Chips(VeinColor * 0.8f, 6));
		URYTactileFX::Flash(this, Loc + Normal * 10.f, VeinColor, 2200.f, 260.f, 0.12f);
		URYTactileFX::Sound(this, StrongHitSound ? StrongHitSound.Get() : PickHitSound.Get(), ERYProcSfx::Crack, Loc, 1.2f, 1.1f + 0.08f * Streak);
		if (!StrongHitSound)
		{
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Loc, 0.8f, 1.4f + 0.1f * Streak);
		}
		if (bMine)
		{
			URYTactileFX::HitStop(Miner, 0.07f, 0.6f);
		}
		break;
	case 2: // shattered
		ARYRockChips::Spawn(this, Loc, OreMesh ? OreMesh->GetMaterial(0) : nullptr, 12);
		URYTactileFX::Burst(this, GetActorLocation() + FVector(0.f, 0.f, 30.f), FVector::UpVector, FRYBurstParams::Dust(FLinearColor(0.36f, 0.32f, 0.27f), 10));
		URYTactileFX::Sound(this, PickHitSound, ERYProcSfx::Crack, Loc, 1.05f, 1.f);
		URYTactileFX::Sound(this, RockBreakSound, ERYProcSfx::Thud, GetActorLocation(), 1.2f, 0.92f);
		if (bMine)
		{
			URYTactileFX::HitStop(Miner, 0.05f, 0.5f);
		}
		break;
	default: // a normal hit: small chips
		ARYRockChips::Spawn(this, Loc, OreMesh ? OreMesh->GetMaterial(0) : nullptr, 5);
		if (NormalHitNiagara)
		{
			URYTactileFX::Burst(this, Loc, Normal, FRYBurstParams::Chips(OreChip, 4), NormalHitNiagara);
		}
		URYTactileFX::Sound(this, PickHitSound, ERYProcSfx::Thud, Loc, 1.0f, FMath::FRandRange(0.88f, 1.05f));
		// (the miner's view already jolts on the pick's contact, G-05)
		break;
	}
}
