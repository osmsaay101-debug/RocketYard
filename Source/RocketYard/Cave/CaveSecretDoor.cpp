#include "Cave/CaveSecretDoor.h"

#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/PS_Prisoner.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"
#include "WorkStations/RYRockChips.h"
#include "WorkStations/Tuktuk.h"
#include "WorkStations/TuktukShape.h"

namespace
{
	/** The slab trembles this long before it moves, and settles this long after it has arrived */
	constexpr float ShudderSeconds = 0.35f;
	constexpr float SettleSeconds = 0.45f;
	/** The slab stops blocking prisoners once this part of its sideways way is done */
	constexpr float PassableShare = 0.75f;
	/** Closing waits while a blocked path is looked at this often */
	constexpr float RetrySeconds = 0.5f;
	/** Somebody stepped in while it closed: it stays open only this long before it tries again */
	constexpr float ReopenedSeconds = 2.f;

	constexpr float LampPullSeconds = 0.28f;
	constexpr float LampEndSeconds = 3.2f;
	constexpr float HandlePullSeconds = 0.35f;
	constexpr float HandleHoldUntil = 0.8f;
	constexpr float HandleEndSeconds = 1.6f;

	const FName TexShiftName(TEXT("TexShift"));
	const FLinearColor StoneDust(0.36f, 0.31f, 0.26f);
	const FLinearColor PaleStoneDust(0.62f, 0.55f, 0.43f);

	float SmoothShare(float A)
	{
		A = FMath::Clamp(A, 0.f, 1.f);
		return A * A * (3.f - 2.f * A);
	}

	/** Stone on stone: sticks and slips, but never goes backwards (the slope stays above 0) */
	float StoneSlide(float A)
	{
		A = FMath::Clamp(A, 0.f, 1.f);
		const float Uneven = A + 0.022f * FMath::Sin(UE_TWO_PI * 3.f * A) + 0.011f * FMath::Sin(UE_TWO_PI * 7.f * A);
		return SmoothShare(Uneven);
	}

	void SetSecretDoorArt(UStaticMeshComponent* Component, const TSoftObjectPtr<UStaticMesh>& Art)
	{
		if (Art.IsNull())
		{
			return;
		}
		UStaticMesh* Mesh = Art.Get();
		if (!Mesh)
		{
			Mesh = LoadObject<UStaticMesh>(nullptr, *Art.ToString(), nullptr, LOAD_NoWarn | LOAD_Quiet);
		}
		if (Mesh && Component->GetStaticMesh() != Mesh)
		{
			Component->SetStaticMesh(Mesh);
		}
	}
}

// =====================================================================================================================
// The [E] spots
// =====================================================================================================================

ACaveSecretLever::ACaveSecretLever()
{
	bReplicates = false;
	PrimaryActorTick.bCanEverTick = false;

	InteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractBox"));
	RootComponent = InteractBox;
	InteractBox->SetMobility(EComponentMobility::Movable);
	InteractBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	InteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	InteractBox->SetGenerateOverlapEvents(false);
	InteractBox->SetCanEverAffectNavigation(false);
}

void ACaveSecretLever::Setup(ACaveSecretDoor* InDoor, bool bInOuter, const FVector& Extent)
{
	Door = InDoor;
	bOuter = bInOuter;
	InteractBox->SetBoxExtent(Extent);
}

float ACaveSecretLever::DistanceTo(const FVector& Point) const
{
	const FVector Local = InteractBox->GetComponentTransform().InverseTransformPositionNoScale(Point);
	const FVector Extent = InteractBox->GetScaledBoxExtent();
	return static_cast<float>(FVector::Dist(Local, Local.BoundToBox(-Extent, Extent)));
}

void ACaveSecretLever::Interact_Implementation(AController* Interactor)
{
	if (HasAuthority() && Door.IsValid())
	{
		Door->PullLever(Cast<APC_PrisonerController>(Interactor), this);
	}
}

FText ACaveSecretLever::GetInteractPrompt_Implementation() const
{
	if (Door.IsValid() && Door->IsOpen())
	{
		return FText::FromString(TEXT("[E] Kapıyı Kapat"));
	}
	return FText::FromString(bOuter ? TEXT("[E] Eğri Feneri Çek") : TEXT("[E] Kapıyı Aç"));
}

// =====================================================================================================================
// The door
// =====================================================================================================================

ACaveSecretDoor::ACaveSecretDoor()
{
	bReplicates = true;
	// One small state that changes a few times a minute: everybody always has it
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(10.f);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	auto AddMesh = [this](const TCHAR* Name, USceneComponent* Parent)
	{
		UStaticMeshComponent* Mesh = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Mesh->SetupAttachment(Parent);
		Mesh->SetMobility(EComponentMobility::Movable);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetGenerateOverlapEvents(false);
		Mesh->SetCanEverAffectNavigation(false);
		return Mesh;
	};

	SlabMesh = AddMesh(TEXT("SlabMesh"), RootComponent);
	SlabMesh->SetCollisionProfileName(TEXT("BlockAll"));
	SlabMesh->CanCharacterStepUpOn = ECB_No;

	OuterLeverRoot = CreateDefaultSubobject<USceneComponent>(TEXT("OuterLeverRoot"));
	OuterLeverRoot->SetupAttachment(RootComponent);
	LampBracketMesh = AddMesh(TEXT("LampBracketMesh"), OuterLeverRoot);
	LampArmMesh = AddMesh(TEXT("LampArmMesh"), OuterLeverRoot);

	InnerLeverRoot = CreateDefaultSubobject<USceneComponent>(TEXT("InnerLeverRoot"));
	InnerLeverRoot->SetupAttachment(RootComponent);
	LeverBaseMesh = AddMesh(TEXT("LeverBaseMesh"), InnerLeverRoot);
	LeverHandleMesh = AddMesh(TEXT("LeverHandleMesh"), InnerLeverRoot);

	SlabArt = TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(TEXT("/Game/Art/Cave/SM_Cave_WorkshopDoor.SM_Cave_WorkshopDoor")));
	LampBracketArt = TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(TEXT("/Game/Art/Cave/SM_SecretDoor_LampBracket.SM_SecretDoor_LampBracket")));
	LampArmArt = TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(TEXT("/Game/Art/Cave/SM_SecretDoor_LampArm.SM_SecretDoor_LampArm")));
	LeverBaseArt = TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(TEXT("/Game/Art/Cave/SM_SecretDoor_LeverBase.SM_SecretDoor_LeverBase")));
	LeverHandleArt = TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(TEXT("/Game/Art/Cave/SM_SecretDoor_LeverHandle.SM_SecretDoor_LeverHandle")));
}

ACaveSecretDoor* ACaveSecretDoor::Get(const UWorld* World)
{
	static TWeakObjectPtr<ACaveSecretDoor> Cached;
	if (!World)
	{
		return nullptr;
	}
	if (ACaveSecretDoor* Door = Cached.Get(); Door && Door->GetWorld() == World)
	{
		return Door;
	}
	for (TActorIterator<ACaveSecretDoor> It(World); It; ++It)
	{
		Cached = *It;
		return *It;
	}
	return nullptr;
}

void ACaveSecretDoor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveSecretDoor, State);
}

void ACaveSecretDoor::ApplyArt()
{
	SetSecretDoorArt(SlabMesh, SlabArt);
	SetSecretDoorArt(LampBracketMesh, LampBracketArt);
	SetSecretDoorArt(LampArmMesh, LampArmArt);
	SetSecretDoorArt(LeverBaseMesh, LeverBaseArt);
	SetSecretDoorArt(LeverHandleMesh, LeverHandleArt);

	OuterLeverRoot->SetRelativeTransform(OuterLeverTransform);
	InnerLeverRoot->SetRelativeTransform(InnerLeverTransform);
	LampArmMesh->SetRelativeLocationAndRotation(LampArmPivot, FRotator::ZeroRotator);
	LeverHandleMesh->SetRelativeLocationAndRotation(LeverHandlePivot, FRotator(HandleRestPitch, 0.f, 0.f));
}

void ACaveSecretDoor::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyArt();
}

void ACaveSecretDoor::BeginPlay()
{
	Super::BeginPlay();
	ApplyArt();

	UWorld* World = GetWorld();
	auto SpawnLever = [this, World](bool bOuter, const FTransform& Lever, const FVector& Center, const FVector& Extent)
	{
		FActorSpawnParameters Params;
		Params.Owner = this;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Params.ObjectFlags |= RF_Transient;
		const FTransform Where(Lever.GetRotation(), Lever.TransformPosition(Center));
		if (ACaveSecretLever* Spot = World->SpawnActor<ACaveSecretLever>(ACaveSecretLever::StaticClass(), Where, Params))
		{
			Spot->Setup(this, bOuter, Extent);
			Levers.Add(Spot);
		}
	};
	SpawnLever(true, OuterLeverRoot->GetComponentTransform(), OuterBoxCenter, OuterBoxExtent);
	SpawnLever(false, InnerLeverRoot->GetComponentTransform(), InnerBoxCenter, InnerBoxExtent);

	PitchAtPull[1] = HandleRestPitch;
	HandleStateChanged(); // a late joiner takes up the movement where it is
}

void ACaveSecretDoor::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(CloseTimer);
	}
	for (ACaveSecretLever* Lever : Levers)
	{
		if (IsValid(Lever))
		{
			Lever->Destroy();
		}
	}
	Levers.Reset();
	Super::EndPlay(EndPlayReason);
}

double ACaveSecretDoor::ServerNow() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	return GS ? GS->GetServerWorldTimeSeconds() : (World ? World->GetTimeSeconds() : 0.0);
}

// =====================================================================================================================
// Server
// =====================================================================================================================

void ACaveSecretDoor::PullLever(APC_PrisonerController* Player, const ACaveSecretLever* Lever)
{
	// Who: a prisoner on his feet in the world
	const ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	if (!HasAuthority() || !Lever || !Levers.Contains(Lever) || !Prisoner || Prisoner->IsAdminSpectating() || Prisoner->IsTased())
	{
		return;
	}
	// How far: the server's own measure, from the eyes the [E] ray starts at
	FVector Eyes = FVector::ZeroVector;
	FVector RayEnd = FVector::ZeroVector;
	Prisoner->GetInteractionTrace(Eyes, RayEnd);
	if (Lever->DistanceTo(Eyes) > LeverUseDistance)
	{
		return;
	}
	// How often
	const bool bOuter = Lever->IsOuter();
	const double Now = ServerNow();
	double& Next = NextPull[bOuter ? 0 : 1];
	if (Now < Next)
	{
		return;
	}
	Next = Now + LeverCooldown;

	(bOuter ? State.OuterPull : State.InnerPull) = Now;
	if (!State.bOpen)
	{
		StartMotion(true, TravelAfter(static_cast<float>(Now - State.MotionStart)));
		if (const APS_Prisoner* PS = bOuter ? Player->GetPlayerState<APS_Prisoner>() : nullptr)
		{
			bool bAlreadyTold = false;
			ToldPlayers.Add(PS->GetPlayerKey(), &bAlreadyTold);
			if (!bAlreadyTold)
			{
				Player->Client_ShowStatusMessage(FText::FromString(TEXT("GİZLİ KAPI! Arkasında eski bir atölye var.")), ENotifySeverity::Success);
			}
		}
	}
	else
	{
		if (!TryClose())
		{
			Player->Client_ShowStatusMessage(FText::FromString(TEXT("Kapının önü boşalınca kapanacak.")), ENotifySeverity::Info);
		}
		ForceNetUpdate(); // the lever moves even if the slab has to wait
		HandleStateChanged();
	}
}

void ACaveSecretDoor::StartMotion(bool bOpen, float FromTravel)
{
	State.bOpen = bOpen;
	State.FromTravel = FromTravel;
	State.MotionStart = ServerNow();
	if (bOpen)
	{
		StartCloseTimer(OpenSeconds);
	}
	else
	{
		GetWorld()->GetTimerManager().ClearTimer(CloseTimer);
	}
	ForceNetUpdate();
	HandleStateChanged();
}

void ACaveSecretDoor::StartCloseTimer(float HoldSeconds)
{
	const float Elapsed = static_cast<float>(ServerNow() - State.MotionStart);
	const float UntilOpen = FMath::Max(0.f, ShudderSeconds + (TravelSeconds - State.FromTravel) - Elapsed);
	GetWorld()->GetTimerManager().SetTimer(CloseTimer, this, &ACaveSecretDoor::OnCloseTimer, UntilOpen + FMath::Max(1.f, HoldSeconds), false);
}

void ACaveSecretDoor::OnCloseTimer()
{
	TryClose();
}

bool ACaveSecretDoor::TryClose()
{
	if (!State.bOpen)
	{
		return true;
	}
	// A lever can turn it round while it is still opening
	const float Travel = TravelAfter(static_cast<float>(ServerNow() - State.MotionStart));
	if (IsPathBlocked(Travel))
	{
		GetWorld()->GetTimerManager().SetTimer(CloseTimer, this, &ACaveSecretDoor::OnCloseTimer, RetrySeconds, false);
		return false;
	}
	StartMotion(false, Travel);
	return true;
}

bool ACaveSecretDoor::IsPathBlocked(float Travel) const
{
	constexpr float Slack = 6.f;
	const FBox Closed = SlabBox();
	const FVector Offset = SlabOffset(Travel);
	// The doorway, from where the slab stands now to its closed place, and the way along the wall
	const FBox Doorway(Closed.Min + FVector(FMath::Min(Offset.X, 0.0), 0.0, 0.0), Closed.Max);
	const FBox AlongWall(Closed.Min + FVector(Offset.X, FMath::Min(Offset.Y, 0.0), 0.0), Closed.Max + FVector(Offset.X, FMath::Max(Offset.Y, 0.0), 0.0));
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (!It->IsAdminSpectating() && (Touches(*It, Doorway, Slack) || Touches(*It, AlongWall, Slack)))
		{
			return true;
		}
	}
	// G-268: a tuktuk that stands or drives in the doorway, by points all over the ground under it
	constexpr double Step = 40.0;
	const FBox Both = Doorway + AlongWall;
	for (TActorIterator<ATuktuk> It(GetWorld()); It; ++It)
	{
		for (double X = TuktukShape::Tail; X < TuktukShape::Nose + Step; X += Step)
		{
			for (double Y = -TuktukShape::HalfWide; Y <= TuktukShape::HalfWide; Y += TuktukShape::HalfWide / 2.0)
			{
				const FVector At = GetActorTransform().InverseTransformPosition(It->GetActorTransform().TransformPosition(FVector(FMath::Min(X, TuktukShape::Nose), Y, 60.0)));
				if (Both.ExpandBy(Slack).IsInsideOrOn(At))
				{
					return true;
				}
			}
		}
	}
	return false;
}

// =====================================================================================================================
// Every machine
// =====================================================================================================================

void ACaveSecretDoor::OnRep_State()
{
	if (HasActorBegunPlay())
	{
		HandleStateChanged();
	}
}

void ACaveSecretDoor::HandleStateChanged()
{
	const double Now = ServerNow();
	const double Pulls[2] = { State.OuterPull, State.InnerPull };
	const UStaticMeshComponent* Arms[2] = { LampArmMesh, LeverHandleMesh };
	for (int32 i = 0; i < 2; ++i)
	{
		if (Pulls[i] == SeenPull[i])
		{
			continue;
		}
		SeenPull[i] = Pulls[i];
		PitchAtPull[i] = static_cast<float>(Arms[i]->GetRelativeRotation().Pitch);
		if (Now - Pulls[i] < 1.0)
		{
			const FVector At = Arms[i]->GetComponentLocation();
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Strain, At, 0.6f, i == 0 ? 1.5f : 1.15f);
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Ratchet, At, 0.5f, i == 0 ? 0.8f : 0.6f);
		}
	}
	if (State.MotionStart != SeenMotion)
	{
		SeenMotion = State.MotionStart;
		// Joined in the middle of it: no sounds and dust for what is already over
		const float Elapsed = static_cast<float>(FMath::Min(Now - State.MotionStart, 1000.0));
		LastElapsed = Elapsed > 0.75f ? Elapsed : -1.f;
	}
	UpdatePose();
	SetActorTickEnabled(true);
}

void ACaveSecretDoor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority() && !State.bOpen)
	{
		const float Travel = TravelAfter(static_cast<float>(ServerNow() - State.MotionStart));
		if (Travel > 0.f && IsPathBlocked(Travel))
		{
			StartMotion(true, Travel); // somebody stepped in: open again from here
			StartCloseTimer(ReopenedSeconds);
		}
	}
	if (!UpdatePose())
	{
		SetActorTickEnabled(false);
	}
}

float ACaveSecretDoor::TravelAfter(float Elapsed) const
{
	const float Moved = FMath::Max(0.f, Elapsed - ShudderSeconds);
	return FMath::Clamp(State.FromTravel + (State.bOpen ? Moved : -Moved), 0.f, TravelSeconds);
}

FVector ACaveSecretDoor::SlabOffset(float Travel) const
{
	return FVector(-SlideBack * SmoothShare(Travel / BackSeconds), SlideSide * StoneSlide((Travel - BackSeconds) / SideSeconds), 0.0);
}

bool ACaveSecretDoor::UpdatePose()
{
	const double Now = ServerNow();
	const float Elapsed = static_cast<float>(FMath::Clamp(Now - State.MotionStart, 0.0, 1000.0));
	const float Travel = TravelAfter(Elapsed);
	const float Arrive = ShudderSeconds + (State.bOpen ? TravelSeconds - State.FromTravel : State.FromTravel);
	const bool bSlabMoves = Elapsed < Arrive + SettleSeconds;

	FVector Offset = SlabOffset(Travel);
	if (Elapsed < ShudderSeconds)
	{
		Offset += URYTactileFX::Tremor(Elapsed, 0.4f * FMath::Sin(UE_PI * Elapsed / ShudderSeconds), 1.f);
	}
	else if (Elapsed < Arrive)
	{
		Offset += URYTactileFX::Tremor(Elapsed, 0.2f, 2.f) * FVector(1.0, 0.4, 1.0);
	}
	else if (bSlabMoves)
	{
		// Heavy stone against its stop: goes a little too far and comes to rest
		const float T = Elapsed - Arrive;
		const float Settle = FMath::Exp(-9.f * T) * FMath::Sin(UE_TWO_PI * 3.5f * T) * (1.f - T / SettleSeconds);
		Offset += State.bOpen ? FVector(0.0, 1.6 * Settle, 0.0) : FVector(1.0 * Settle, 0.0, 0.0);
	}
	PoseSlab(Offset, Travel);
	UpdateSlipping(bSlabMoves);
	PlayMotionFx(LastElapsed, Elapsed, Travel);
	LastElapsed = Elapsed;

	const float SinceOuter = static_cast<float>(FMath::Clamp(Now - State.OuterPull, 0.0, 1000.0));
	const float SinceInner = static_cast<float>(FMath::Clamp(Now - State.InnerPull, 0.0, 1000.0));
	LampArmMesh->SetRelativeRotation(FRotator(LampPitch(SinceOuter), 0.f, 0.f));
	LeverHandleMesh->SetRelativeRotation(FRotator(HandlePitch(SinceInner), 0.f, 0.f));

	return bSlabMoves || Slipping.Num() > 0 || SinceOuter < LampEndSeconds || SinceInner < HandleEndSeconds;
}

void ACaveSecretDoor::PoseSlab(const FVector& Offset, float Travel)
{
	SlabMesh->SetRelativeLocation(Offset);

	const bool bPassable = SlabOffset(Travel).Y >= SlideSide * PassableShare && Travel > BackSeconds;
	const ECollisionResponse Pawns = bPassable ? ECR_Ignore : ECR_Block;
	if (SlabMesh->GetCollisionResponseToChannel(ECC_Pawn) != Pawns)
	{
		SlabMesh->SetCollisionResponseToChannel(ECC_Pawn, Pawns);
	}

	// The rock material reads its pictures by world position: tell it how far the slab has gone, or they would swim
	if (GetNetMode() == NM_DedicatedServer || (SlabMaterials.Num() == 0 && Offset.IsNearlyZero()))
	{
		return;
	}
	if (SlabMaterials.Num() == 0)
	{
		for (int32 i = 0; i < SlabMesh->GetNumMaterials(); ++i)
		{
			UMaterialInstanceDynamic* Material = nullptr;
			if (UMaterialInterface* Parent = SlabMesh->GetMaterial(i))
			{
				Material = UMaterialInstanceDynamic::Create(Parent, this);
				Material->SetFlags(RF_Transient); // an editor picture must not end up in the saved map
				SlabMesh->SetMaterial(i, Material);
			}
			SlabMaterials.Add(Material);
		}
	}
	const FVector Shift = GetActorTransform().TransformVector(Offset);
	for (UMaterialInstanceDynamic* Material : SlabMaterials)
	{
		if (Material)
		{
			Material->SetVectorParameterValue(TexShiftName, FLinearColor(Shift.X, Shift.Y, Shift.Z, 0.f));
		}
	}
}

FBox ACaveSecretDoor::SlabBox() const
{
	if (const UStaticMesh* Mesh = SlabMesh->GetStaticMesh())
	{
		return Mesh->GetBoundingBox();
	}
	return FBox(FVector(-30.0, -160.0, 0.0), FVector(30.0, 160.0, 390.0));
}

bool ACaveSecretDoor::Touches(const ACH_Prisoner* Prisoner, const FBox& Box, float Slack) const
{
	const UCapsuleComponent* Capsule = IsValid(Prisoner) ? Prisoner->GetCapsuleComponent() : nullptr;
	if (!Capsule)
	{
		return false;
	}
	const FVector At = GetActorTransform().InverseTransformPosition(Capsule->GetComponentLocation());
	const double HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
	if (At.Z - HalfHeight > Box.Max.Z || At.Z + HalfHeight < Box.Min.Z)
	{
		return false;
	}
	const double Dx = At.X - FMath::Clamp(At.X, Box.Min.X, Box.Max.X);
	const double Dy = At.Y - FMath::Clamp(At.Y, Box.Min.Y, Box.Max.Y);
	return Dx * Dx + Dy * Dy < FMath::Square(FMath::Max(1.0, Capsule->GetScaledCapsuleRadius() + Slack));
}

void ACaveSecretDoor::UpdateSlipping(bool bSlabMoves)
{
	const FBox Now = SlabBox().ShiftBy(SlabMesh->GetRelativeLocation());
	for (int32 i = Slipping.Num() - 1; i >= 0; --i)
	{
		ACH_Prisoner* Prisoner = Slipping[i].Get();
		if (!Prisoner || !Touches(Prisoner, Now, 0.f))
		{
			if (Prisoner)
			{
				Prisoner->GetCapsuleComponent()->IgnoreComponentWhenMoving(SlabMesh, false);
			}
			Slipping.RemoveAtSwap(i);
		}
	}
	if (!bSlabMoves || !GetWorld())
	{
		return;
	}
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		// Some way into the box already: leaning on the rough stone is not enough
		if (Touches(*It, Now, -8.f) && !Slipping.Contains(*It))
		{
			It->GetCapsuleComponent()->IgnoreComponentWhenMoving(SlabMesh, true);
			Slipping.Add(*It);
		}
	}
}

float ACaveSecretDoor::LampPitch(float SincePull) const
{
	if (SincePull >= LampEndSeconds)
	{
		return 0.f;
	}
	if (SincePull < LampPullSeconds)
	{
		return FMath::Lerp(PitchAtPull[0], LampPullPitch, FMath::InterpEaseOut(0.f, 1.f, SincePull / LampPullSeconds, 2.f));
	}
	const float T = SincePull - LampPullSeconds;
	return LampPullPitch * FMath::Exp(-2.4f * T) * FMath::Cos(UE_TWO_PI * 0.85f * T);
}

float ACaveSecretDoor::HandlePitch(float SincePull) const
{
	if (SincePull < HandlePullSeconds)
	{
		return FMath::Lerp(PitchAtPull[1], HandlePullPitch, SmoothShare(SincePull / HandlePullSeconds));
	}
	return FMath::Lerp(HandlePullPitch, HandleRestPitch, SmoothShare((SincePull - HandleHoldUntil) / (HandleEndSeconds - HandleHoldUntil)));
}

void ACaveSecretDoor::PlayMotionFx(float Before, float Now, float Travel)
{
	const float Arrive = ShudderSeconds + (State.bOpen ? TravelSeconds - State.FromTravel : State.FromTravel);
	if (Before >= Arrive || !HasActorBegunPlay() || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	APlayerController* Viewer = GetWorld()->GetFirstPlayerController();
	if (!Viewer)
	{
		return;
	}
	FVector ViewAt;
	FRotator ViewDir;
	Viewer->GetPlayerViewPoint(ViewAt, ViewDir);
	const double ViewDistance = FVector::Dist(ViewAt, GetActorLocation());
	if (ViewDistance > 4000.0)
	{
		return;
	}

	const FBox Box = SlabBox();
	const FTransform Slab = SlabMesh->GetComponentTransform();
	auto SlabPoint = [&Box, &Slab](float X, float Y, float Z) // 0..1 across the slab
	{
		return Slab.TransformPosition(FVector(FMath::Lerp(Box.Min.X, Box.Max.X, X), FMath::Lerp(Box.Min.Y, Box.Max.Y, Y), FMath::Lerp(Box.Min.Z, Box.Max.Z, Z)));
	};
	auto Crossed = [Before, Now](float When) { return Before < When && Now >= When; };
	const FVector Middle = SlabPoint(0.5f, 0.5f, 0.4f);
	const FVector Base = SlabPoint(0.5f, 0.5f, 0.01f);
	const FVector Out = GetActorForwardVector();

	if (Crossed(0.f))
	{
		// The shudder: grit falls out of the joint around the stone
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Middle, 0.7f, 0.5f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, SlabPoint(1.f, 0.5f, 0.9f), 0.7f, 0.6f);
		for (int32 i = 0; i < 3; ++i)
		{
			URYTactileFX::Burst(this, SlabPoint(1.f, 0.15f + 0.35f * i, 0.93f), FVector::DownVector, FRYBurstParams::Dust(StoneDust, 5));
		}
		ARYRockChips::Spawn(this, SlabPoint(1.f, FMath::FRandRange(0.2f, 0.8f), 0.85f), SlabMesh->GetMaterial(0), 5);
	}
	if (Crossed(ShudderSeconds))
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Middle, 0.9f, 0.6f);
		URYTactileFX::Burst(this, SlabPoint(1.f, 0.05f, 0.5f), Out, FRYBurstParams::Dust(PaleStoneDust, 6));
		URYTactileFX::Burst(this, SlabPoint(1.f, 0.95f, 0.5f), Out, FRYBurstParams::Dust(PaleStoneDust, 6));
	}
	// Where the way back and the way along the wall meet
	const float Corner = ShudderSeconds + FMath::Abs(BackSeconds - State.FromTravel);
	if ((State.bOpen ? State.FromTravel < BackSeconds : State.FromTravel > BackSeconds) && Crossed(Corner))
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Base, 0.8f, 0.6f);
		URYTactileFX::Puff(this, Base, FVector::UpVector, StoneDust, 0.9f);
		URYTactileFX::ShakeNearby(this, Base, 600.f, 0.2f);
	}
	if (Now > ShudderSeconds && Now < Arrive)
	{
		const double Time = GetWorld()->GetTimeSeconds();
		if (Time >= NextGrind)
		{
			NextGrind = Time + FMath::FRandRange(0.14f, 0.2f);
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Ratchet, Base, 0.55f, FMath::FRandRange(0.34f, 0.42f));
			if (FMath::RandBool())
			{
				URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, Base, 0.6f, FMath::FRandRange(0.45f, 0.6f));
			}
		}
		if (Time >= NextDust)
		{
			NextDust = Time + 0.2f;
			URYTactileFX::Burst(this, SlabPoint(FMath::FRand(), FMath::FRand(), 0.01f), FVector::UpVector, FRYBurstParams::Dust(StoneDust, 4));
		}
		if (ViewDistance < 900.0)
		{
			if (ACH_Prisoner* Me = Cast<ACH_Prisoner>(Viewer->GetPawn()))
			{
				URYTactileFX::CameraTremor(Me, 0.16f * static_cast<float>(1.0 - ViewDistance / 900.0));
			}
		}
	}
	if (Crossed(Arrive))
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Base, 1.f, State.bOpen ? 0.55f : 0.45f);
		URYTactileFX::Puff(this, Base, FVector::UpVector, PaleStoneDust, 1.3f);
		URYTactileFX::ShakeNearby(this, Base, 800.f, State.bOpen ? 0.25f : 0.35f);
	}
}

// =====================================================================================================================
// Pictures
// =====================================================================================================================

void ACaveSecretDoor::Debug_ShowOpen(float Alpha)
{
	Alpha = FMath::Clamp(Alpha, 0.f, 1.f);
	SetActorTickEnabled(false);
	ApplyArt();
	const float Travel = Alpha * TravelSeconds;
	PoseSlab(SlabOffset(Travel), Travel);
	const float Pulled = SmoothShare(Alpha * 4.f); // the levers are down soon after the start and stay so for the picture
	LampArmMesh->SetRelativeRotation(FRotator(LampPullPitch * Pulled, 0.f, 0.f));
	LeverHandleMesh->SetRelativeRotation(FRotator(FMath::Lerp(HandleRestPitch, HandlePullPitch, Pulled), 0.f, 0.f));

	if (Alpha <= 0.f && !HasActorBegunPlay())
	{
		// Closed again in the editor: give the slab its own materials back, nothing is left to be saved with the map
		for (int32 i = 0; i < SlabMaterials.Num(); ++i)
		{
			if (SlabMaterials[i])
			{
				SlabMesh->SetMaterial(i, SlabMaterials[i]->Parent);
			}
		}
		SlabMaterials.Reset();
	}
}
