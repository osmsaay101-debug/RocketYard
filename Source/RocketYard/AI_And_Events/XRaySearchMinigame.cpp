#include "AI_And_Events/XRaySearchMinigame.h"

#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/BridgeDetectorGate.h"
#include "AI_And_Events/GuardRules.h"
#include "AI_And_Events/XRaySearchRules.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYTrade.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Avatar.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandPoses.h"
#include "Player/RYHandRig.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace XRaySearch
{
	// The arch of the checkpoint seen from the gate's trigger (cm)
	const FVector ArchAt(35.0, 110.0, 65.0);
	const FVector ArchHalf(18.0, 96.0, 125.0);
	constexpr int32 NumBeams = 4;

	constexpr float WaitForGuard = 14.f; // he does not get there: it is over
	constexpr float AtMost = 60.f;       // whatever happens
	constexpr float Linger = 2.5f;       // the actor stays for the ending on his screen

	// His own body as he sees it when he looks down (the mesh's space: faces +Y, its left is +X)
	constexpr double LeansBack = 70.0;            // far more than it could be: so chest, belt and thigh lie one behind the other in his view
	constexpr double NeckHeight = 118.0;
	const FVector NeckFromEye(0.0, 0.0, -44.0); // ahead, right, up
	constexpr float OwnSize = 0.85f;             // a little smaller, so that the guard before him has room
	const FVector Pockets[3] = { FVector(9.0, 12.5, 97.0), FVector(-8.0, 13.5, 75.0), FVector(14.0, 7.0, 55.0) };
	// The same three on the standing body everybody else sees: ahead, right, up from the middle of the capsule
	const FVector OnBody[3] = { FVector(12.5, -9.0, 9.0), FVector(13.5, 8.0, -13.0), FVector(6.0, -14.0, -38.0) };

	constexpr double PaddleAt = 27.0; // from the middle of the handle to the middle of the paddle
	constexpr float PieceSize = 7.f;
}

const FTransform& AXRaySearch::DetectorInHand()
{
	// The fist of the guard's taser pose (AI_GuardPatrol.cpp): the handle runs through it, the paddle on the thumb's side, its flat side ahead
	static const FTransform AimingHand(FQuat(0.64668f, -0.05960f, -0.75994f, -0.02729f), FVector(-8.77f, 42.10f, 107.14f), FVector(100.f));
	static const FTransform Held(FRotator(0.f, 90.f, 0.f), FVector(-5.8f, 52.5f, 105.5f));
	static const FTransform InHand = Held.GetRelativeTransform(AimingHand);
	return InHand;
}

AXRaySearch::AXRaySearch()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;
	SetNetUpdateFrequency(20.f);

	Barrier = CreateDefaultSubobject<UBoxComponent>(TEXT("Barrier"));
	Barrier->SetBoxExtent(XRaySearch::ArchHalf);
	Barrier->SetCollisionProfileName(TEXT("BlockAll"));
	Barrier->SetCanEverAffectNavigation(false);
	RootComponent = Barrier;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cylinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	for (int32 i = 0; i < XRaySearch::NumBeams; ++i)
	{
		UStaticMeshComponent* Beam = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Beam%d"), i));
		Beam->SetupAttachment(Barrier);
		Beam->SetStaticMesh(Cylinder.Object);
		Beam->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Beam->SetCanEverAffectNavigation(false);
		Beam->SetCastShadow(false);
		Beam->SetRelativeRotation(FRotator(0.f, 0.f, 90.f)); // across the arch
		Beam->SetRelativeLocation(FVector(0.0, 0.0, -80.0 + i * 45.0));
		Beam->SetRelativeScale3D(FVector(0.016, 0.016, XRaySearch::ArchHalf.Y / 50.0));
		Beams.Add(Beam);
	}

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Wand(TEXT("/Game/Art/Security/SM_HandDetector.SM_HandDetector"));
	DetectorMesh = Wand.Object;
	static ConstructorHelpers::FObjectFinder<USoundBase> BeepFinder(TEXT("/Game/Audio/Environment/SFX_Detector_Beep.SFX_Detector_Beep"));
	BeepSound = BeepFinder.Object;
	static ConstructorHelpers::FObjectFinder<USoundBase> CaughtFinder(TEXT("/Game/Audio/Environment/SFX_Detector_Caught.SFX_Detector_Caught"));
	CaughtSound = CaughtFinder.Object;
	static ConstructorHelpers::FObjectFinder<USoundBase> ClothFinder(TEXT("/Game/Audio/Environment/SFX_Detector_Cloth.SFX_Detector_Cloth"));
	ClothSound = ClothFinder.Object;
}

void AXRaySearch::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AXRaySearch, Prisoner);
	DOREPLIFETIME(AXRaySearch, Guard);
	DOREPLIFETIME(AXRaySearch, State);
	DOREPLIFETIME(AXRaySearch, Spot);
	DOREPLIFETIME(AXRaySearch, ShownAlong);
}

// =====================================================================================================================
// Server
// =====================================================================================================================

AXRaySearch* AXRaySearch::Of(const ACH_Prisoner* Who)
{
	if (Who && Who->GetWorld())
	{
		for (TActorIterator<AXRaySearch> It(Who->GetWorld()); It; ++It)
		{
			if (It->Prisoner == Who && !It->IsOver())
			{
				return *It;
			}
		}
	}
	return nullptr;
}

AXRaySearch* AXRaySearch::Begin(ABridgeDetectorGate* InGate, ACH_Prisoner* Who)
{
	UWorld* World = InGate ? InGate->GetWorld() : nullptr;
	if (!World || !InGate->HasAuthority() || !Who || !Who->GetController() || !Who->GetStashComponent())
	{
		return nullptr;
	}
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Who);
	const AGS_IslandState* GS = World->GetGameState<AGS_IslandState>();
	if (!Tactile || Tactile->GetActiveStation() || Who->IsTased() || Who->IsGettingUp() || Who->IsSeated() || Who->IsAdminSpectating() || Who->IsArrestPending()
		|| (GS && GS->CurrentPhase == EDayPhase::Night)) // nobody is searched at night: whoever is seen is chased
	{
		return nullptr;
	}
	AAI_GuardPatrol* Searcher = AAI_GuardPatrol::FindXRaySearcher(World, InGate->GetActorLocation(), Who);
	if (!Searcher)
	{
		return nullptr;
	}
	const FTransform At(InGate->GetActorRotation(), InGate->GetActorTransform().TransformPositionNoScale(XRaySearch::ArchAt));
	AXRaySearch* It = World->SpawnActorDeferred<AXRaySearch>(StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!It)
	{
		return nullptr;
	}
	It->Gate = InGate;
	It->Prisoner = Who;
	It->Guard = Searcher;
	It->Spot = Who->GetActorLocation();
	It->Pieces = 0;
	for (const FInventoryItemData& Item : Who->GetStashComponent()->SecretStash)
	{
		It->Pieces += FMath::Max(1, Item.Quantity);
	}
	It->FinishSpawning(At);
	Searcher->BeginXRaySearch(It);
	Who->SetHandsUp(true); // (G-176: whoever has them up can drop nothing)
	if (!Tactile->ServerBeginSession(It))
	{
		It->Finish(false);
		return nullptr;
	}
	return It;
}

void AXRaySearch::GuardArrived()
{
	if (!HasAuthority() || State != EXRaySearch::Coming)
	{
		return;
	}
	State = EXRaySearch::Scanning;
	OnRep_State();
	ForceNetUpdate();
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	if (!Tactile || !Tactile->ServerBeginSession(this)) // the same session, now with its rules
	{
		Finish(false);
	}
}

void AXRaySearch::Finish(bool bClean)
{
	if (!HasAuthority() || IsOver())
	{
		return;
	}
	State = bClean ? EXRaySearch::Clean : EXRaySearch::Caught;
	OnRep_State(); // opens the way
	ForceNetUpdate();
	if (IsValid(Prisoner))
	{
		Prisoner->SetHandsUp(false);
		if (URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner); Tactile && Tactile->IsWorkingAt(this) && !Tactile->GetServerTask())
		{
			Tactile->ServerEndSession(ERYTactileEndReason::Interrupted);
		}
	}
	AAI_GuardPatrol* By = IsValid(Guard) && Guard->GetXRaySearch() == this ? Guard.Get() : nullptr;
	if (ABridgeDetectorGate* At = Gate.Get())
	{
		At->SearchOver(Prisoner, By, bClean);
	}
	else if (!bClean && IsValid(Prisoner) && Prisoner->GetStashComponent())
	{
		Prisoner->GetStashComponent()->ConfiscateContraband();
	}
	if (By)
	{
		By->EndXRaySearch(Prisoner, bClean);
	}
	SetLifeSpan(XRaySearch::Linger); // the session that has just ended still holds this actor
}

void AXRaySearch::TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward)
{
	Finish(Outcome == 1);
}

void AXRaySearch::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	Finish(false); // (does nothing after TaskServerFinished): stepping back, walking off or lying on the ground saves nothing
}

TSharedPtr<FRYTaskLogic> AXRaySearch::MakeHandGame() const
{
	// The player's machine is only asked when the server has begun it
	return HasAuthority() && State != EXRaySearch::Scanning ? TSharedPtr<FRYTaskLogic>() : MakeShared<RYSearch::FLogic>();
}

void AXRaySearch::TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const
{
	const FGuardRulesRow& R = FGuardRulesRow::Get();
	Out = { static_cast<float>(FMath::Max(1, Pieces)), static_cast<float>(R.XRayWindow.X), static_cast<float>(R.XRayWindow.Y), static_cast<float>(R.XRayCross.X), static_cast<float>(R.XRayCross.Y) };
}

// =====================================================================================================================
// Every machine
// =====================================================================================================================

void AXRaySearch::BeginPlay()
{
	Super::BeginPlay();
	for (UStaticMeshComponent* Beam : Beams)
	{
		URYTactileFX::Paint(Beam, FLinearColor(1.f, 0.05f, 0.03f), 14.f);
	}
	OnRep_Who();
	ShowBarrier();
}

void AXRaySearch::EndPlay(const EEndPlayReason::Type Reason)
{
	if (HasAuthority() && Reason == EEndPlayReason::Destroyed)
	{
		Finish(false); // somebody took it away in the middle
	}
	LetGo();
	Super::EndPlay(Reason);
}

void AXRaySearch::LetGo()
{
	if (AAI_GuardPatrol* Was = Told.Get())
	{
		Was->MoveIgnoreActorRemove(this);
		if (Was->ShownSearch == this)
		{
			Was->ShownSearch = nullptr;
		}
	}
	Told.Reset();
	if (IsValid(Detector))
	{
		Detector->DestroyComponent();
	}
	Detector = nullptr;
}

void AXRaySearch::OnRep_Who()
{
	if (Told.Get() == Guard || !HasActorBegunPlay() && !IsActorBeginningPlay())
	{
		return;
	}
	LetGo();
	if (IsValid(Guard))
	{
		Told = Guard;
		Guard->ShownSearch = this;
		Guard->MoveIgnoreActorAdd(this); // he may stand on the other side
	}
}

void AXRaySearch::ShowBarrier()
{
	const bool bShut = !IsOver();
	Barrier->SetCollisionEnabled(bShut ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	for (UStaticMeshComponent* Beam : Beams)
	{
		Beam->SetVisibility(bShut);
	}
}

void AXRaySearch::OnRep_State()
{
	ShowBarrier();
	if (State == EXRaySearch::Caught && !bMine && IsValid(Prisoner)) // his own machine has beeped already
	{
		URYTactileFX::Sound(this, CaughtSound, ERYProcSfx::Click, Prisoner->GetActorLocation(), 0.9f);
	}
}

const URYTactileComponent* AXRaySearch::Session() const
{
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	return Tactile && Tactile->IsWorkingAt(this) ? Tactile : nullptr;
}

const FRYTaskLogic* AXRaySearch::Rules() const
{
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	if (bMine)
	{
		return Tactile ? Tactile->GetLocalTask() : nullptr;
	}
	return HasAuthority() && Tactile && Tactile->IsWorkingAt(this) ? Tactile->GetServerTask() : nullptr;
}

float AXRaySearch::GetAlong() const
{
	const FRYTaskLogic* Logic = Rules();
	return Logic ? static_cast<float>(static_cast<const RYSearch::FLogic*>(Logic)->Along()) : ShownAlong / 50.f;
}

void AXRaySearch::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority() && !IsOver())
	{
		Age += DeltaSeconds;
		const URYTactileComponent* Tactile = IsValid(Prisoner) && Prisoner->GetController() ? Session() : nullptr;
		Alone = Tactile ? 0.f : Alone + DeltaSeconds;
		const bool bGuardLost = !IsValid(Guard) || !Guard->IsAtXRaySearch(this);
		if (bGuardLost || Alone > 0.3f || Age > XRaySearch::AtMost || (State == EXRaySearch::Coming && Age > XRaySearch::WaitForGuard))
		{
			Finish(false);
			if (URYTactileComponent* Still = URYTactileComponent::FindFor(Prisoner); Still && Still->IsWorkingAt(this))
			{
				Still->ServerEndSession(ERYTactileEndReason::Interrupted); // (Finish leaves a running game alone: usually it is what called it)
			}
			return;
		}
		if (const FRYTaskLogic* Logic = Tactile->GetServerTask())
		{
			ShownAlong = static_cast<int16>(FMath::RoundToInt(static_cast<const RYSearch::FLogic*>(Logic)->Along() * 50.0));
		}
	}
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const float Want = GetAlong();
	SmoothAlong = Rules() ? Want : FMath::FInterpTo(SmoothAlong, Want, DeltaSeconds, 12.f);
	ShowDetector(DeltaSeconds);
	Beep(DeltaSeconds);
}

FVector AXRaySearch::PocketAt(double Zone, FVector& OutOf) const
{
	const double At = FMath::Clamp(Zone, 0.0, 2.0);
	const int32 A = FMath::Min(static_cast<int32>(At), 1);
	const double T = At - A;
	if (bMine && Front)
	{
		const FTransform& On = Front->GetComponentTransform();
		const double Out = FrontClothes ? 1.0 + (FrontClothes->GetBellyGrowth() - 1.0) * 0.8 : 1.0;
		FVector P = FMath::Lerp(XRaySearch::Pockets[A], XRaySearch::Pockets[A + 1], T);
		P.Y *= Out;
		OutOf = On.GetUnitAxis(EAxis::Y);
		return On.TransformPosition(P);
	}
	const FRotationMatrix Turn(FRotator(0.0, Prisoner ? Prisoner->GetActorRotation().Yaw : 0.0, 0.0));
	OutOf = Turn.GetUnitAxis(EAxis::X);
	return (Prisoner ? Prisoner->GetActorLocation() : GetActorLocation()) + Turn.TransformVector(FMath::Lerp(XRaySearch::OnBody[A], XRaySearch::OnBody[A + 1], T));
}

bool AXRaySearch::GetDetectorPlace(FTransform& Out) const
{
	if ((State != EXRaySearch::Scanning && !(bMine && Rules())) || !IsValid(Prisoner) || !IsValid(Guard))
	{
		return false;
	}
	const double Along = SmoothAlong;
	FVector OutOf;
	const FVector On = PocketAt(Along - 0.5, OutOf);
	// Near the cloth over a pocket, a hand's breadth away between them
	const double Off = FMath::Abs(FMath::Frac(FMath::Max(Along, 0.0)) - 0.5);
	const double Away = Along < 0.0 || Along > 3.0 ? 1.0 : FMath::SmoothStep(0.20, 0.46, Off);
	const FVector Forward = FRotator(0.0, Prisoner->GetActorRotation().Yaw, 0.0).Vector();
	const FVector Right = FVector::UpVector ^ Forward;
	const FVector Paddle = On + OutOf * (7.0 + 9.0 * Away) - FVector::UpVector * (FMath::Min(Along, 0.0) * 14.0);
	// The handle comes from the guard's right hand, which is on the prisoner's left; the flat side looks at the cloth
	FVector Shaft = bMine ? Right * 0.45 - Forward * 0.90 : Right * 0.90 - Forward * 0.44;
	Shaft = (Shaft - OutOf * (Shaft | OutOf) * (bMine ? 1.0 : 0.6)).GetSafeNormal();
	const FQuat Turn = FRotationMatrix::MakeFromZX(Shaft, -OutOf).ToQuat();
	Out = FTransform(Turn, Paddle - Shaft * XRaySearch::PaddleAt);
	return true;
}

void AXRaySearch::ShowDetector(float DeltaSeconds)
{
	// Out of his pocket for the search and the sign after it
	const bool bInHand = State != EXRaySearch::Coming && IsValid(Guard) && DetectorMesh && Guard->GetAct() >= EGuardAct::Scan && Guard->GetAct() <= EGuardAct::Take;
	if (bInHand && !Detector)
	{
		Detector = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
		Detector->SetStaticMesh(DetectorMesh);
		Detector->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Detector->SetCanEverAffectNavigation(false);
		Detector->RegisterComponent();
		Detector->AttachToComponent(Guard->GetMesh(), FAttachmentTransformRules::KeepRelativeTransform, TEXT("RightHand"));
		Detector->SetRelativeTransform(DetectorInHand());
	}
	if (!Detector)
	{
		return;
	}
	Detector->SetVisibility(bInHand);
	// The lamp at its end: green, yellow the nearer it is to something, red when it has it
	LampAge += DeltaSeconds;
	const FRYTaskLogic* Logic = bMine ? Rules() : nullptr;
	const float Near = Logic ? static_cast<float>(static_cast<const RYSearch::FLogic*>(Logic)->Near()) : 0.f;
	const bool bCaught = State == EXRaySearch::Caught || (Logic && Logic->Outcome == 2);
	const FLinearColor Colour = bCaught ? FLinearColor(1.f, 0.03f, 0.02f) : FMath::Lerp(FLinearColor(0.05f, 1.f, 0.12f), FLinearColor(1.f, 0.45f, 0.02f), Near);
	const int32 Lamp = Detector->GetMaterialIndex(TEXT("Lamp"));
	if (Lamp != INDEX_NONE)
	{
		UMaterialInstanceDynamic* M = Cast<UMaterialInstanceDynamic>(Detector->GetMaterial(Lamp));
		if (!M && URYTactileFX::GlowMaterial())
		{
			M = Detector->CreateDynamicMaterialInstance(Lamp, URYTactileFX::GlowMaterial());
		}
		if (M)
		{
			M->SetVectorParameterValue(TEXT("Color"), Colour);
			M->SetScalarParameterValue(TEXT("Glow"), bCaught ? 22.f : FMath::Lerp(16.f, 3.f, FMath::Clamp(LampAge / 0.12f, 0.f, 1.f)));
		}
	}
}

void AXRaySearch::Beep(float DeltaSeconds)
{
	const FRYTaskLogic* Logic = Rules();
	if (State != EXRaySearch::Scanning || !Detector || (Logic && Logic->Outcome != 0))
	{
		return;
	}
	const double Near = bMine && Logic ? static_cast<const RYSearch::FLogic*>(Logic)->Near() : 0.35;
	BeepIn -= DeltaSeconds;
	if (BeepIn <= 0.f)
	{
		BeepIn = static_cast<float>(FMath::Lerp(0.85, 0.10, FMath::Pow(Near, 1.4)));
		LampAge = 0.f;
		URYTactileFX::Sound(this, BeepSound, ERYProcSfx::Click, Detector->GetComponentLocation(), 0.55f, 1.f + 0.12f * static_cast<float>(Near));
	}
	BeepIn = FMath::Min(BeepIn, static_cast<float>(FMath::Lerp(0.85, 0.10, FMath::Pow(Near, 1.4))));
}

// =====================================================================================================================
// His own machine
// =====================================================================================================================

void AXRaySearch::TactileLocalBegin(ACH_Prisoner* Who)
{
	bMine = true;
	Keys = 0;
	Slide = 0.f;
	Said = INVTEXT("Kımıldama! Gardiyan geliyor.");
	SaidTone = ERYTactileHudTone::Warn;
	if (!Who || !Who->GetController() || Front)
	{
		return;
	}
	LookBefore = Who->GetControlRotation();
	Front = NewObject<USkeletalMeshComponent>(this, NAME_None, RF_Transient);
	Front->SetSkeletalMesh(UCOMP_Avatar::BodyMesh());
	Front->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Front->SetCastShadow(false);
	Front->SetUsingAbsoluteLocation(true);
	Front->SetUsingAbsoluteRotation(true);
	Front->SetUsingAbsoluteScale(true);
	Front->SetWorldScale3D(FVector(XRaySearch::OwnSize));
	Front->SetupAttachment(RootComponent);
	Front->RegisterComponent();
	FrontClothes = NewObject<UCOMP_Avatar>(this, NAME_None, RF_Transient);
	FrontClothes->bFaceMoves = false;
	FrontClothes->SetLeader(Front);
	FrontClothes->RegisterComponent();
	if (const UCOMP_Avatar* Worn = Who->GetAvatarComponent())
	{
		FrontClothes->Wear(Worn->GetLook());
	}
	for (const TCHAR* Bone : { TEXT("Neck"), TEXT("LeftArm"), TEXT("RightArm"), TEXT("LeftLeg"), TEXT("RightLeg") })
	{
		Front->HideBoneByName(Bone, PBO_None);
	}
	Front->SetVisibility(false, true);

	const UCOMP_PrisonerStash* Stash = Who->GetStashComponent();
	for (const FInventoryItemData& Item : Stash->SecretStash)
	{
		const FRYTradeGoodsRow* Row = FRYTrade::FindGoods(Item.ItemId);
		UStaticMesh* Mesh = Row && Row->Models.Num() > 0 ? Row->Models[0].LoadSynchronous() : nullptr;
		for (int32 n = 0; n < FMath::Clamp(Item.Quantity, 1, 6) && Goods.Num() < 6; ++n)
		{
			UStaticMeshComponent* Piece = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
			Piece->SetStaticMesh(Mesh ? Mesh : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")));
			Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Piece->SetCastShadow(false);
			Piece->SetUsingAbsoluteLocation(true);
			Piece->SetUsingAbsoluteRotation(true);
			Piece->SetUsingAbsoluteScale(true);
			Piece->SetupAttachment(RootComponent);
			Piece->RegisterComponent();
			Piece->SetVisibility(false);
			Goods.Add(Piece);
			GoodsSize.Add(XRaySearch::PieceSize / FMath::Max(1.f, static_cast<float>(Piece->GetStaticMesh()->GetBounds().SphereRadius) * 1.5f));
		}
	}
}

void AXRaySearch::TactileLocalInput(ACH_Prisoner* Who, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (Action != ERYTactileAction::Press && Action != ERYTactileAction::Release)
	{
		return;
	}
	const bool bHeld = Keys > 0;
	Keys = FMath::Clamp(Keys + (Action == ERYTactileAction::Press ? 1 : -1), 0, 2);
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Who);
	if (Tactile && bHeld != (Keys > 0))
	{
		Tactile->LocalTaskInput(Keys > 0 ? RYSearch::InHide : RYSearch::InShow);
	}
}

void AXRaySearch::HandGameEvent(ACH_Prisoner* Who, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	if (!Who)
	{
		return;
	}
	const FVector Here = Who->GetActorLocation() + FVector(0.0, 0.0, 30.0);
	switch (Event.Id)
	{
	case RYSearch::EvHide:
		URYTactileFX::Sound(this, ClothSound, ERYProcSfx::Rustle, Here, 0.8f);
		Said = INVTEXT("Basılı tut!");
		SaidTone = ERYTactileHudTone::Good;
		break;
	case RYSearch::EvEarly:
		URYTactileFX::Sound(this, ClothSound, ERYProcSfx::Rustle, Here, 0.9f, 1.2f);
		Said = INVTEXT("Erken! Bir daha kıpırdarsan anlar.");
		SaidTone = ERYTactileHudTone::Bad;
		break;
	case RYSearch::EvSaved:
		URYTactileFX::Sound(this, ClothSound, ERYProcSfx::Rustle, Here, 0.5f, 0.85f);
		Said = INVTEXT("Fark etmedi.");
		SaidTone = ERYTactileHudTone::Good;
		break;
	case RYSearch::EvCaught:
		URYTactileFX::Sound(this, CaughtSound, ERYProcSfx::Click, Here, 1.f);
		URYTactileFX::Kick(Who, 0.6f);
		Said = Event.B == 1 ? INVTEXT("Erken bıraktın, dedektör öttü!") : Event.B == 2 ? INVTEXT("Elini gördü!") : INVTEXT("Dedektör öttü!");
		SaidTone = ERYTactileHudTone::Bad;
		break;
	case RYSearch::EvClear:
		Said = INVTEXT("Temiz.");
		SaidTone = ERYTactileHudTone::Good;
		break;
	default:
		break;
	}
}

void AXRaySearch::PlaceFront(const FVector& Eye, float Yaw)
{
	if (!Front)
	{
		return;
	}
	const FRotationMatrix Turn(FRotator(0.0, Yaw, 0.0));
	const FVector Forward = Turn.GetUnitAxis(EAxis::X);
	const double A = FMath::DegreesToRadians(XRaySearch::LeansBack);
	const FVector Up = FVector::UpVector * FMath::Cos(A) - Forward * FMath::Sin(A);
	const FVector Out = Forward * FMath::Cos(A) + FVector::UpVector * FMath::Sin(A);
	const FVector Neck = Eye + Turn.TransformVector(XRaySearch::NeckFromEye);
	const double High = XRaySearch::NeckHeight * Front->GetComponentScale().Z;
	Front->SetWorldLocationAndRotation(Neck - Up * High, FRotationMatrix::MakeFromZY(Up, Out).ToQuat());
}

void AXRaySearch::TactileLocalTick(ACH_Prisoner* Who, float DeltaSeconds, const FRYTactileAim& Aim)
{
	APlayerController* PC = Who ? Cast<APlayerController>(Who->GetController()) : nullptr;
	if (!PC)
	{
		return;
	}
	const FRYTaskLogic* Logic = Rules();
	const bool bLooksDown = Logic != nullptr;
	// He looks at the guard while he comes, then down at himself; the view goes a little with the detector
	const FVector To = IsValid(Guard) ? Guard->GetActorLocation() - Who->GetActorLocation() : Who->GetActorForwardVector();
	FRotator Want(0.0, To.Rotation().Yaw, 0.0);
	if (bLooksDown)
	{
		const float Along = FMath::Clamp(SmoothAlong, 0.f, 3.f);
		Want.Pitch = -65.f + 17.f * FMath::Clamp(Along - 0.4f, 0.f, 1.f);
		Want.Yaw += FMath::Lerp(-2.5f, 2.f, Along / 3.f) - 2.f * Slide;
	}
	const FRotator Is = PC->GetControlRotation();
	PC->SetControlRotation(FMath::RInterpTo(Is, Want, DeltaSeconds, bLooksDown ? 5.f : 4.f));

	const UCameraComponent* Camera = Who->FindComponentByClass<UCameraComponent>();
	const FVector Eye = Camera ? Camera->GetComponentLocation() : Aim.ViewLoc;
	PlaceFront(Eye, static_cast<float>(PC->GetControlRotation().Yaw));
	if (Front && bLooksDown && !Front->IsVisible())
	{
		Front->SetVisibility(true, true);
	}
	ShowGoods(Logic, DeltaSeconds);
}

void AXRaySearch::ShowGoods(const FRYTaskLogic* Logic, float DeltaSeconds)
{
	const RYSearch::FLogic* L = static_cast<const RYSearch::FLogic*>(Logic);
	if (!L || !Prisoner)
	{
		return;
	}
	const int32 Next = L->Next();
	const float Before = Slide;
	Slide = FMath::FInterpTo(Slide, L->bHidden ? 1.f : 0.f, DeltaSeconds, L->bHidden ? 22.f : 9.f);
	if (Next >= 0 && !L->bHidden && Before < 0.25f)
	{
		HandZone = Next; // it goes on to the next pocket when it is back
	}
	const FQuat Body = Front ? Front->GetComponentQuat() : Prisoner->GetActorQuat();
	const FVector Left = Body.GetAxisX(), Up = Body.GetAxisZ();
	int32 InPocket[RYSearch::Zones] = {};
	for (int32 i = 0; i < Goods.Num(); ++i)
	{
		const int32 Z = L->ZoneOf(i);
		const int32 Nth = InPocket[Z]++;
		FVector Out;
		FVector At = PocketAt(Z, Out) + Out * 2.5 + Up * 1.5 + Left * (Nth * 4.5 - 1.0);
		if (Z == HandZone)
		{
			At += (-Left * 10.0 - Out * 3.5) * Slide; // pushed aside, under the cloth
		}
		Goods[i]->SetVisibility(true);
		Goods[i]->SetWorldLocationAndRotation(At, Body * FRotator(20.f, 35.f + Nth * 50.f, 12.f).Quaternion());
		Goods[i]->SetWorldScale3D(FVector(GoodsSize[i] * (Z == HandZone ? 1.f - 0.55f * Slide : 1.f)));
	}

	// The left hand: beside the pocket it waits for, over the piece when he presses
	URYFirstPersonHands* Hands = Prisoner->GetFirstPersonHands();
	const UCameraComponent* Camera = Prisoner->FindComponentByClass<UCameraComponent>();
	if (!Hands || !Camera)
	{
		return;
	}
	FVector Out;
	const FVector Pocket = PocketAt(HandZone, Out);
	const bool bTwitch = L->bHeld && !L->bHidden;
	// It waits at his left side, clear of what he has to see
	const double Side = Front ? FMath::Max(13.0, 24.0 - XRaySearch::Pockets[HandZone].X * XRaySearch::OwnSize) : 13.0;
	const FVector Rest = Pocket + Left * Side + Out * 5.0;
	const FVector Over = Pocket + Out * 4.5 + Left * (3.0 - 8.0 * Slide);
	const FVector At = FMath::Lerp(Rest, Over, static_cast<double>(FMath::Max(Slide, bTwitch ? 0.35f : 0.f)));
	// The palm on the cloth, the fingers across the chest, the further down the more they point down the leg
	const FVector Fingers = (-Left - Up * (0.25 + 0.6 * HandZone)).GetSafeNormal();
	const FQuat Turn = FRotationMatrix::MakeFromXZ(-Out, Fingers ^ -Out).ToQuat();
	Hands->HoldSmall(FRYHandRig::Left, ERYHandPose::Cup, FTransform(Turn, At).GetRelativeTransform(FTransform(Camera->GetComponentQuat(), Camera->GetComponentLocation())), true);
}

void AXRaySearch::TactileLocalEnd(ACH_Prisoner* Who)
{
	APlayerController* PC = Who ? Cast<APlayerController>(Who->GetController()) : nullptr;
	if (PC && Front)
	{
		PC->SetControlRotation(FRotator(0.0, LookBefore.Yaw, 0.0));
	}
	bMine = false;
	if (FrontClothes)
	{
		FrontClothes->DestroyComponent();
	}
	FrontClothes = nullptr;
	if (Front)
	{
		TArray<USceneComponent*> On;
		Front->GetChildrenComponents(true, On);
		for (USceneComponent* Child : On)
		{
			Child->DestroyComponent();
		}
		Front->DestroyComponent();
	}
	Front = nullptr;
	for (UStaticMeshComponent* Piece : Goods)
	{
		Piece->DestroyComponent();
	}
	Goods.Empty();
	GoodsSize.Empty();
}

bool AXRaySearch::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	Out.Title = INVTEXT("X-RAY ARAMASI");
	Out.bThin = true;
	Out.Status = Said;
	Out.StatusTone = SaidTone;
	const RYSearch::FLogic* L = static_cast<const RYSearch::FLogic*>(Rules());
	if (L && Said.EqualTo(INVTEXT("Kımıldama! Gardiyan geliyor.")))
	{
		Out.Status = INVTEXT("Dedektör cebe girerken eşyayı sakla");
		Out.StatusTone = ERYTactileHudTone::Neutral;
	}
	if (L)
	{
		int32 Of = 0, Done = 0;
		for (const RYSearch::FLogic::FZone& Z : L->Zone)
		{
			Of += Z.bLoaded ? 1 : 0;
			Done += Z.bSaved ? 1 : 0;
		}
		Out.TallyOf = Of;
		Out.TallyDone = Done;
		Out.Controls.Add(FRYTactileHudControl(INVTEXT("LMB"), INVTEXT("Basılı tut: sakla"), L->Next() >= 0));
		Out.Controls.Add(FRYTactileHudControl(INVTEXT("E"), INVTEXT("Basılı tut: sakla")));
	}
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("ESC"), INVTEXT("Teslim ol")));
	return true;
}
