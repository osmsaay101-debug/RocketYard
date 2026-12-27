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
#include "GameFramework/PlayerState.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Avatar.h"
#include "Player/COMP_PrisonerStash.h"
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

	// The three pockets on the standing body: ahead, right, up from the middle of the capsule (his right hand has to get there)
	const FVector OnBody[3] = { FVector(14.0, 7.0, 9.0), FVector(15.0, 2.0, -14.0), FVector(9.0, 13.0, -38.0) };

	// He sees himself from the guard's side, past the guard: ahead, right, up from the middle of his capsule
	const FVector ViewFrom(135.0, 118.0, 22.0);
	const FVector ViewTo(12.0, 4.0, -2.0);
	constexpr float ViewAngle = 58.f;

	constexpr double PaddleAt = 27.0; // from the middle of the handle to the middle of the paddle
	constexpr float PieceSize = 9.f;

	/** Server: who has been searched before (whoever has not learns it first) */
	TSet<TWeakObjectPtr<const APlayerState>> Knows;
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

	View = CreateDefaultSubobject<UCameraComponent>(TEXT("View"));
	View->SetupAttachment(Barrier);
	View->SetUsingAbsoluteLocation(true);
	View->SetUsingAbsoluteRotation(true);
	View->SetFieldOfView(XRaySearch::ViewAngle);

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
	DOREPLIFETIME(AXRaySearch, ShownCover);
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
	bLearns = IsValid(Prisoner) && !XRaySearch::Knows.Contains(Prisoner->GetPlayerState());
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
	if (PC && PC->PlayerState)
	{
		XRaySearch::Knows.Add(PC->PlayerState);
	}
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
	Out = { static_cast<float>(FMath::Max(1, Pieces)), static_cast<float>(R.XRayWindow.X), static_cast<float>(R.XRayWindow.Y), static_cast<float>(R.XRayCross.X), static_cast<float>(R.XRayCross.Y), bLearns ? 1.f : 0.f };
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
	GiveViewBack(GetWorld()->GetFirstPlayerController());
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
			const RYSearch::FLogic* L = static_cast<const RYSearch::FLogic*>(Logic);
			ShownAlong = static_cast<int16>(FMath::RoundToInt(L->Along() * 50.0));
			ShownCover = static_cast<int8>(L->bHidden ? L->Next() : -1);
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
	const FRotationMatrix Turn(FRotator(0.0, Prisoner ? Prisoner->GetActorRotation().Yaw : 0.0, 0.0));
	OutOf = Turn.GetUnitAxis(EAxis::X);
	FVector P = FMath::Lerp(XRaySearch::OnBody[A], XRaySearch::OnBody[A + 1], T);
	if (const UCOMP_Avatar* Worn = Prisoner ? Prisoner->GetAvatarComponent() : nullptr)
	{
		P.X *= 1.0 + (Worn->GetBellyGrowth() - 1.0) * (At < 1.5 ? 0.9 : 0.3); // a big belly stands out further
	}
	return (Prisoner ? Prisoner->GetActorLocation() : GetActorLocation()) + Turn.TransformVector(P);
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
	const FVector Paddle = On + OutOf * (7.0 + 9.0 * Away) + FVector::UpVector * ((FMath::Max(0.5 - Along, 0.0) - FMath::Max(Along - 2.5, 0.0)) * 26.0); // it comes from above, so that he sees what he has to cover
	// The handle comes from the guard's right hand, which is on the prisoner's left; the flat side looks at the cloth
	FVector Shaft = Right * 0.90 - Forward * 0.44;
	Shaft = (Shaft - OutOf * (Shaft | OutOf) * 0.6).GetSafeNormal();
	const FQuat Turn = FRotationMatrix::MakeFromZX(Shaft, -OutOf).ToQuat();
	Out = FTransform(Turn, Paddle - Shaft * XRaySearch::PaddleAt);
	return true;
}

bool AXRaySearch::GetCoverHand(FVector& OutAt, FVector& OutPalm, FVector& OutFingers) const
{
	const RYSearch::FLogic* L = static_cast<const RYSearch::FLogic*>(Rules());
	const int32 Zone = L ? (L->bHidden ? L->Next() : -1) : State == EXRaySearch::Scanning ? ShownCover : -1;
	if (Zone < 0 || !IsValid(Prisoner))
	{
		return false;
	}
	FVector Out;
	OutAt = PocketAt(Zone, Out) + Out * 3.0;
	OutPalm = -Out;
	// Across the chest; the further down the more the fingers point down the leg
	const FVector Left = Out ^ FVector::UpVector;
	OutFingers = (Left * (1.0 - 0.35 * Zone) + FVector::UpVector * (0.25 - 0.55 * Zone)).GetSafeNormal();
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
	Why = 0;
	if (!Who || !Who->GetController() || Goods.Num() > 0)
	{
		return;
	}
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
		break;
	case RYSearch::EvSaved:
		URYTactileFX::Sound(this, ClothSound, ERYProcSfx::Rustle, Here, 0.5f, 0.85f);
		break;
	case RYSearch::EvCaught:
		URYTactileFX::Sound(this, CaughtSound, ERYProcSfx::Click, Here, 1.f);
		Why = static_cast<int32>(Event.B);
		break;
	default:
		break;
	}
}

void AXRaySearch::TakeView(APlayerController* PC)
{
	const FVector Middle = Prisoner->GetActorLocation();
	const FRotationMatrix Turn(FRotator(0.0, Prisoner->GetActorRotation().Yaw, 0.0));
	const FVector To = Middle + Turn.TransformVector(XRaySearch::ViewTo);
	FVector From = Middle + Turn.TransformVector(XRaySearch::ViewFrom);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(XRayView), false, this);
	Params.AddIgnoredActor(Prisoner);
	Params.AddIgnoredActor(Guard);
	FHitResult Hit;
	if (GetWorld()->SweepSingleByChannel(Hit, To, From, FQuat::Identity, ECC_Camera, FCollisionShape::MakeSphere(10.f), Params))
	{
		From = Hit.Location;
	}
	View->SetWorldLocationAndRotation(From, (To - From).Rotation());
	if (PC->GetViewTarget() != this)
	{
		PC->SetViewTarget(this); // at once: on a way there he would look through his own head
	}
}

void AXRaySearch::GiveViewBack(APlayerController* PC)
{
	if (PC && PC->GetViewTarget() == this && PC->GetPawn())
	{
		PC->SetViewTarget(PC->GetPawn());
	}
}

void AXRaySearch::TactileLocalTick(ACH_Prisoner* Who, float DeltaSeconds, const FRYTactileAim& Aim)
{
	APlayerController* PC = Who ? Cast<APlayerController>(Who->GetController()) : nullptr;
	if (!PC)
	{
		return;
	}
	const FRYTaskLogic* Logic = Rules();
	// He faces the guard; as soon as the detector is there he sees himself from outside
	const FVector To = IsValid(Guard) ? Guard->GetActorLocation() - Who->GetActorLocation() : Who->GetActorForwardVector();
	PC->SetControlRotation(FMath::RInterpTo(PC->GetControlRotation(), FRotator(0.0, To.Rotation().Yaw, 0.0), DeltaSeconds, 5.f));
	if (Logic)
	{
		TakeView(PC);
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
	const FQuat Body = FRotator(0.0, Prisoner->GetActorRotation().Yaw, 0.0).Quaternion();
	const FVector Right = Body.GetAxisY();
	int32 InPocket[RYSearch::Zones] = {};
	for (int32 i = 0; i < Goods.Num(); ++i)
	{
		const int32 Z = L->ZoneOf(i);
		const int32 Nth = InPocket[Z]++;
		FVector Out;
		const FVector Pocket = PocketAt(Z, Out);
		if (Z == Next && Nth == 0)
		{
			PieceAt = Pocket + Out * 2.5;
		}
		const float Under = Z == HandZone ? Slide : 0.f; // under his hand, into the cloth
		Goods[i]->SetVisibility(true);
		Goods[i]->SetWorldLocationAndRotation(Pocket + Out * (2.5 - 3.0 * Under) + Right * (Nth * 5.0), Body * FRotator(20.f, 35.f + Nth * 50.f, 12.f).Quaternion());
		Goods[i]->SetWorldScale3D(FVector(GoodsSize[i] * (1.f - 0.5f * Under)));
	}
}

void AXRaySearch::TactileLocalEnd(ACH_Prisoner* Who)
{
	APlayerController* PC = Who ? Cast<APlayerController>(Who->GetController()) : nullptr;
	GiveViewBack(PC);
	bMine = false;
	for (UStaticMeshComponent* Piece : Goods)
	{
		Piece->DestroyComponent();
	}
	Goods.Empty();
	GoodsSize.Empty();
}

bool AXRaySearch::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	// G-223: only signs, at the piece the detector comes to: wait, press, hold, let go
	Out.Title = INVTEXT("X-RAY ARAMASI");
	Out.bSigns = true;
	const RYSearch::FLogic* L = static_cast<const RYSearch::FLogic*>(Rules());
	auto Say = [&Out](const FText& Word, ERYTactileHudTone Tone)
	{
		Out.SignWord = Word;
		Out.SignTone = Tone;
	};
	if (!L)
	{
		return true; // the guard comes (the alarm has said so)
	}
	Out.bSignAt = !PieceAt.IsZero();
	Out.SignAt = PieceAt;
	if (L->Outcome == 2)
	{
		Say(Why == 1 ? INVTEXT("Erken bıraktın!") : Why == 2 ? INVTEXT("Elini çok tuttun!") : INVTEXT("Eşya açıkta kaldı!"), ERYTactileHudTone::Bad);
	}
	else if (L->bHidden)
	{
		Out.MouseSign = ERYMouseSign::Left;
		Out.SignRing = static_cast<float>(L->Left());
		Say(L->bLearns ? INVTEXT("Bırakma, dedektör geçsin") : INVTEXT("Bırakma"), ERYTactileHudTone::Good);
	}
	else if (L->Next() < 0)
	{
		Say(INVTEXT("Kurtardın"), ERYTactileHudTone::Good);
	}
	else if (L->bHeld)
	{
		Out.bSignNow = true;
		Say(INVTEXT("Bırak!"), ERYTactileHudTone::Bad);
	}
	else if (L->IsCue())
	{
		Out.MouseSign = ERYMouseSign::Left;
		Out.SignRing = 1.f;
		Out.bSignNow = true;
		Say(L->bLearns ? INVTEXT("Basılı tut, eşyayı ört!") : INVTEXT("Basılı tut!"), ERYTactileHudTone::Bad);
	}
	else
	{
		Out.SignRing = static_cast<float>(L->Coming());
		Say(L->bLearns ? INVTEXT("Dedektörü bekle") : INVTEXT("Bekle"), ERYTactileHudTone::Neutral);
	}
	return true;
}
