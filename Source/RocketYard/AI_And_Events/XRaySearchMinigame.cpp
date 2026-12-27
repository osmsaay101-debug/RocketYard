#include "AI_And_Events/XRaySearchMinigame.h"

#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/BridgeDetectorGate.h"
#include "AI_And_Events/GuardRules.h"
#include "AI_And_Events/XRaySearchRules.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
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
	constexpr float AtMost = 75.f;       // whatever happens
	constexpr float Linger = 2.5f;       // the actor stays for the ending on his screen

	// The three pockets on the standing body: ahead, right, up from the middle of the capsule 
	const FVector OnBody[3] = { FVector(14.0, 7.0, 9.0), FVector(15.0, 2.0, -14.0), FVector(9.0, 13.0, -38.0) };

	// He sees himself from the guard's side, past the guard: ahead, right, up from the middle of his capsule
	const FVector ViewFrom(135.0, 118.0, 22.0);
	const FVector ViewTo(12.0, 4.0, -2.0);
	constexpr float ViewAngle = 58.f;

	constexpr double PaddleAt = 27.0; // from the middle of the handle to the middle of the paddle

	// The inside of a pocket (build_pocket_g224.py): seen from its origin along +X, the goods lie in a plane before the outer cloth
	const FVector PocketSet(0.0, 0.0, 40000.0); // from the search: far from everything that is lit
	constexpr double PocketDeep = 34.0;         // cm from the eye to that plane
	constexpr double PocketUnit = 20.0;         // cm for 1 of the rules
	constexpr float PocketAngle = 74.f;
	constexpr double HandScale = 0.045;         // for one step of the look
	constexpr float ShockAfter = 0.7f;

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
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PocketFinder(TEXT("/Game/Art/Security/SM_PocketInside.SM_PocketInside"));
	PocketMesh = PocketFinder.Object;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> WrapFinder(TEXT("/Game/Art/Security/SM_GoodsWrap.SM_GoodsWrap"));
	WrapMesh = WrapFinder.Object;
}

void AXRaySearch::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AXRaySearch, Prisoner);
	DOREPLIFETIME(AXRaySearch, Guard);
	DOREPLIFETIME(AXRaySearch, State);
	DOREPLIFETIME(AXRaySearch, Spot);
	DOREPLIFETIME(AXRaySearch, ShownAlong);
	DOREPLIFETIME(AXRaySearch, ShownSway);
	DOREPLIFETIME(AXRaySearch, bInPlace);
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
	const AGS_IslandState* GS = World ? World->GetGameState<AGS_IslandState>() : nullptr;
	if (!World || !InGate->HasAuthority() || !Who || (GS && GS->CurrentPhase == EDayPhase::Night)) // nobody is searched at night: whoever is seen is chased
	{
		return nullptr;
	}
	return Start(InGate, AAI_GuardPatrol::FindXRaySearcher(World, InGate->GetActorLocation(), Who), Who,
		FTransform(InGate->GetActorRotation(), InGate->GetActorTransform().TransformPositionNoScale(XRaySearch::ArchAt)));
}

AXRaySearch* AXRaySearch::BeginBy(AAI_GuardPatrol* By, ACH_Prisoner* Who)
{
	if (!By || !By->HasAuthority() || !Who)
	{
		return nullptr;
	}
	if (URYTactileComponent* Tactile = URYTactileComponent::FindFor(Who); Tactile && Tactile->GetActiveStation())
	{
		Tactile->ServerEndSession(ERYTactileEndReason::Interrupted); // he drops what he is doing
	}
	return Start(nullptr, By, Who, FTransform(Who->GetActorLocation()));
}

AXRaySearch* AXRaySearch::Start(ABridgeDetectorGate* InGate, AAI_GuardPatrol* By, ACH_Prisoner* Who, const FTransform& At)
{
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Who);
	if (!By || !Tactile || !Who->GetController() || !Who->GetStashComponent() || Tactile->GetActiveStation() || Who->IsTased() || Who->IsGettingUp() || Who->IsSeated()
		|| Who->IsAdminSpectating() || Who->IsArrestPending())
	{
		return nullptr;
	}
	AXRaySearch* It = By->GetWorld()->SpawnActorDeferred<AXRaySearch>(StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!It)
	{
		return nullptr;
	}
	It->Gate = InGate;
	It->bInPlace = InGate == nullptr;
	It->Prisoner = Who;
	It->Guard = By;
	It->Spot = Who->GetActorLocation();
	It->ShowBarrier();
	It->FinishSpawning(At);
	By->BeginXRaySearch(It);
	Who->SetHandsUp(true); // (G-176: whoever has them up can drop nothing)
	if (!Tactile->ServerBeginSession(It))
	{
		It->Finish(0);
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
	Pieces = 0;
	if (const UCOMP_PrisonerStash* Stash = IsValid(Prisoner) ? Prisoner->GetStashComponent() : nullptr)
	{
		for (const FInventoryItemData& Item : Stash->SecretStash)
		{
			Pieces += FMath::Max(1, Item.Quantity);
		}
	}
	bLearns = IsValid(Prisoner) && !XRaySearch::Knows.Contains(Prisoner->GetPlayerState());
	OnRep_State();
	ForceNetUpdate();
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	if (!Tactile || !Tactile->ServerBeginSession(this)) // the same session, now with its rules
	{
		Finish(0);
	}
}

void AXRaySearch::Finish(int32 Taken, bool bShock)
{
	if (!HasAuthority() || IsOver())
	{
		return;
	}
	State = Taken == 0 ? EXRaySearch::Clean : EXRaySearch::Caught;
	OnRep_State(); // opens the way
	ForceNetUpdate();
	if (IsValid(Prisoner))
	{
		Prisoner->SetHandsUp(false);
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent(); Stash && Taken >= 2)
		{
			Stash->ConfiscateContraband();
		}
		if (URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner); Tactile && Tactile->IsWorkingAt(this) && !Tactile->GetServerTask())
		{
			Tactile->ServerEndSession(ERYTactileEndReason::Interrupted);
		}
	}
	if (ABridgeDetectorGate* At = Gate.Get())
	{
		At->SearchOver(Prisoner);
	}
	if (AAI_GuardPatrol* By = IsValid(Guard) && Guard->GetXRaySearch() == this ? Guard.Get() : nullptr)
	{
		By->EndXRaySearch(Prisoner, Taken);
	}
	ShockIn = bShock ? XRaySearch::ShockAfter : -1.f; // when he has seen what happened, and the session is closed
	SetLifeSpan(XRaySearch::Linger); // the session that has just ended still holds this actor
}

void AXRaySearch::TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	UCOMP_PrisonerStash* Stash = IsValid(Prisoner) ? Prisoner->GetStashComponent() : nullptr;
	if (Event.Id != RYSearch::EvCaught || static_cast<int32>(Event.B) != 1 || !Stash)
	{
		return;
	}
	// The first pocket: only what was in it
	const RYSearch::FLogic& L = static_cast<const RYSearch::FLogic&>(Logic);
	const int32 Zone = static_cast<int32>(Event.A);
	const int32 Gone = Stash->ConfiscatePieces([&L, Zone](int32 Piece) { return Piece < L.Pieces && L.ZoneOf(Piece) == Zone; });
	if (PC && Gone > 0)
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Gardiyan bir cebini buldu: %d kaçak gitti. Bir daha yakalanırsan hücredesin!"), Gone)), ENotifySeverity::Danger);
	}
}

void AXRaySearch::TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward)
{
	if (PC && PC->PlayerState)
	{
		XRaySearch::Knows.Add(PC->PlayerState);
	}
	const int32 Lost = Outcome == 1 ? static_cast<const RYSearch::FLogic&>(Logic).Lost : 2;
	if (PC)
	{
		PC->Client_ShowStatusMessage(Lost == 0 ? INVTEXT("Gardiyan: Temizsin, geç.") : Lost == 1 ? INVTEXT("Gardiyan: Kalanı temiz, geç.") : INVTEXT("İkinci cepte de yakalandın! Hepsine el konuldu."),
			Lost == 0 ? ENotifySeverity::Success : Lost == 1 ? ENotifySeverity::Warning : ENotifySeverity::Danger);
	}
	Finish(Lost, Lost >= 2);
}

void AXRaySearch::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	// (Does nothing after TaskServerFinished.) Stepping back or walking off is running away from him; lying on the ground saves nothing either
	Finish(2, Reason == ERYTactileEndReason::Cancelled || Reason == ERYTactileEndReason::TooFar);
}

TSharedPtr<FRYTaskLogic> AXRaySearch::MakeHandGame() const
{
	// The player's machine is only asked when the server has begun it
	return HasAuthority() && State != EXRaySearch::Scanning ? TSharedPtr<FRYTaskLogic>() : MakeShared<RYSearch::FLogic>();
}

void AXRaySearch::TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const
{
	const FGuardRulesRow& R = FGuardRulesRow::Get();
	Out = { static_cast<float>(FMath::Max(1, Pieces)), R.PocketSeconds, R.PocketSpeed, R.PocketFaster, R.PocketAlarm, bLearns ? 1.f : 0.f };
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
		Finish(0); // somebody took it away in the middle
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
	const bool bShut = !IsOver() && !bInPlace;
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
	if (HasAuthority() && ShockIn > 0.f)
	{
		ShockIn -= DeltaSeconds;
		if (ShockIn <= 0.f && IsValid(Prisoner) && !Prisoner->IsTased())
		{
			Prisoner->ApplyTaserStun(IsValid(Guard) ? Guard->GetStunSeconds() : 3.f);
			Prisoner->ArrestAfterStun(); // and from there to the cell
			if (IsValid(Guard))
			{
				Guard->Multicast_PlayTaserZap();
			}
		}
	}
	if (HasAuthority() && !IsOver())
	{
		Age += DeltaSeconds;
		const URYTactileComponent* Tactile = IsValid(Prisoner) && Prisoner->GetController() ? Session() : nullptr;
		Alone = Tactile ? 0.f : Alone + DeltaSeconds;
		const bool bGuardLost = !IsValid(Guard) || !Guard->IsAtXRaySearch(this);
		if (bGuardLost || Alone > 0.3f || Age > XRaySearch::AtMost || (State == EXRaySearch::Coming && Age > XRaySearch::WaitForGuard))
		{
			const bool bHisFault = !bGuardLost && Alone > 0.3f;
			Finish(bHisFault ? 2 : 0);
			if (APC_PrisonerController* PC = !bHisFault && IsValid(Prisoner) ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
			{
				PC->Client_ShowStatusMessage(INVTEXT("Gardiyan aramayı yarım bıraktı, geç!"), ENotifySeverity::Success);
			}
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
			ShownSway = static_cast<int8>(FMath::RoundToInt(FMath::Clamp(L->Phase == RYSearch::PhScan ? L->LightX : 0.0, -1.0, 1.0) * 50.0));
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
	const FRYTaskLogic* Logic = Rules();
	const double Sway = Logic ? (static_cast<const RYSearch::FLogic*>(Logic)->Phase == RYSearch::PhScan ? static_cast<const RYSearch::FLogic*>(Logic)->LightX : 0.0) : ShownSway / 50.0;
	const FVector Paddle = On + Right * (Sway * 5.0) + OutOf * (7.0 + 9.0 * Away) + FVector::UpVector * ((FMath::Max(0.5 - Along, 0.0) - FMath::Max(Along - 2.5, 0.0)) * 26.0);
	// The handle comes from the guard's right hand, which is on the prisoner's left; the flat side looks at the cloth
	FVector Shaft = Right * 0.90 - Forward * 0.44;
	Shaft = (Shaft - OutOf * (Shaft | OutOf) * 0.6).GetSafeNormal();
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
	const RYSearch::FLogic* L = static_cast<const RYSearch::FLogic*>(Logic);
	const float Near = L ? static_cast<float>(L->Near()) : 0.f;
	const bool bCaught = State == EXRaySearch::Caught || (Logic && Logic->Outcome == 2);
	const FLinearColor Colour = bCaught || (L && L->bTouches) ? FLinearColor(1.f, 0.03f, 0.02f) : FMath::Lerp(FLinearColor(0.05f, 1.f, 0.12f), FLinearColor(1.f, 0.45f, 0.02f), Near);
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
	const double Near = Logic ? static_cast<const RYSearch::FLogic*>(Logic)->Near() : 0.35;
	BeepIn -= DeltaSeconds;
	if (BeepIn <= 0.f)
	{
		BeepIn = static_cast<float>(FMath::Lerp(0.85, 0.10, FMath::Pow(Near, 1.4)));
		LampAge = 0.f;
		URYTactileFX::Sound(this, BeepSound, ERYProcSfx::Click, bInside ? View->GetComponentLocation() : Detector->GetComponentLocation(), 0.55f, 1.f + 0.12f * static_cast<float>(Near));
	}
	BeepIn = FMath::Min(BeepIn, static_cast<float>(FMath::Lerp(0.85, 0.10, FMath::Pow(Near, 1.4))));
}

// =====================================================================================================================
// His own machine
// =====================================================================================================================

FVector AXRaySearch::InPocket(double X, double Y, double Before) const
{
	return GetActorLocation() + XRaySearch::PocketSet + FVector(XRaySearch::PocketDeep - Before, X * XRaySearch::PocketUnit, Y * XRaySearch::PocketUnit);
}

void AXRaySearch::MakePocket()
{
	const FVector Eye = GetActorLocation() + XRaySearch::PocketSet;
	auto Mesh = [this](UStaticMesh* What)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
		C->SetStaticMesh(What);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetUsingAbsoluteLocation(true);
		C->SetUsingAbsoluteRotation(true);
		C->SetUsingAbsoluteScale(true);
		C->SetLightingChannels(false, true, false); // neither sun nor moon
		C->SetupAttachment(RootComponent);
		C->RegisterComponent();
		C->SetWorldRotation(FRotator::ZeroRotator);
		C->SetVisibility(false);
		return C;
	};
	auto Light = [this](float Lumens, float Radius, bool bShadow)
	{
		UPointLightComponent* C = NewObject<UPointLightComponent>(this, NAME_None, RF_Transient);
		C->SetUsingAbsoluteLocation(true);
		C->SetupAttachment(RootComponent);
		C->SetIntensityUnits(ELightUnits::Lumens);
		C->SetIntensity(Lumens);
		C->SetAttenuationRadius(Radius);
		C->SetSourceRadius(3.f);
		C->SetCastShadows(bShadow);
		C->SetLightingChannels(false, true, false);
		C->RegisterComponent();
		C->SetVisibility(false);
		return C;
	};
	Pocket = Mesh(PocketMesh);
	Pocket->SetWorldLocation(Eye);
	if (Pocket->GetNumMaterials() > 0)
	{
		Pocket->CreateDynamicMaterialInstance(0);
	}
	Wrap = Mesh(WrapMesh);
	PocketLight = Light(3.6f, 160.f, true);
	PocketLight->SetWorldLocation(Eye + FVector(4.0, -9.0, 12.0));
	PocketLight->SetLightColor(FLinearColor(1.f, 0.86f, 0.70f));
	ScanLight = Light(0.8f, 30.f, false);
	for (const FInventoryItemData& Item : Prisoner->GetStashComponent()->SecretStash)
	{
		const FRYTradeGoodsRow* Row = FRYTrade::FindGoods(Item.ItemId);
		UStaticMesh* Model = Row && Row->Models.Num() > 0 ? Row->Models[0].LoadSynchronous() : nullptr;
		for (int32 n = 0; n < FMath::Max(1, Item.Quantity) && Goods.Num() < 15; ++n)
		{
			Goods.Add(Mesh(Model ? Model : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"))));
		}
	}
}

void AXRaySearch::TactileLocalBegin(ACH_Prisoner* Who)
{
	bMine = true;
	bPressed = false;
	Hand = FVector2D::ZeroVector;
	if (Who && Who->GetController() && Who->GetStashComponent() && !Pocket)
	{
		MakePocket();
	}
}

bool AXRaySearch::TactileLocalLook(ACH_Prisoner* Who, const FVector2D& Move)
{
	Hand += Move * XRaySearch::HandScale;
	Hand.X = FMath::Clamp(Hand.X, -RYSearch::HalfWide, RYSearch::HalfWide);
	Hand.Y = FMath::Clamp(Hand.Y, -RYSearch::HalfHigh, RYSearch::HalfHigh);
	return true;
}

bool AXRaySearch::TactilePointer(FVector& OutAt) const
{
	const RYSearch::FLogic* L = bInside ? static_cast<const RYSearch::FLogic*>(Rules()) : nullptr;
	if (!L || L->Phase == RYSearch::PhShut || L->Outcome != 0)
	{
		return false;
	}
	OutAt = InPocket(Hand.X, Hand.Y, 3.0);
	return true;
}

void AXRaySearch::TactileLocalInput(ACH_Prisoner* Who, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Who);
	if (!Tactile || (Action != ERYTactileAction::Press && Action != ERYTactileAction::Release))
	{
		return;
	}
	bPressed = Action == ERYTactileAction::Press;
	Tactile->LocalTaskInput(bPressed ? RYSearch::InGrab : RYSearch::InDrop, FMath::RoundToInt32(Hand.X * 100.0), FMath::RoundToInt32(Hand.Y * 100.0));
}

void AXRaySearch::HandGameEvent(ACH_Prisoner* Who, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	if (!Who)
	{
		return;
	}
	const RYSearch::FLogic& L = static_cast<const RYSearch::FLogic&>(Logic);
	const FVector Here = bInside ? View->GetComponentLocation() + FVector(20.0, 0.0, 0.0) : Who->GetActorLocation() + FVector(0.0, 0.0, 30.0);
	switch (Event.Id)
	{
	case RYSearch::EvOpen:
		Hand = FVector2D(0.0, 0.15);
		Shown = FVector2D(L.GoodsX, L.GoodsY);
		URYTactileFX::Sound(this, ClothSound, ERYProcSfx::Rustle, Here, 0.8f);
		break;
	case RYSearch::EvGrab:
		URYTactileFX::Sound(this, ClothSound, ERYProcSfx::Rustle, Here, 0.6f, 1.15f);
		break;
	case RYSearch::EvSaved:
		URYTactileFX::Sound(this, ClothSound, ERYProcSfx::Rustle, Here, 0.5f, 0.85f);
		break;
	case RYSearch::EvCaught:
		URYTactileFX::Sound(this, CaughtSound, ERYProcSfx::Click, Here, 1.f);
		break;
	default:
		break;
	}
}

void AXRaySearch::TakeView(APlayerController* PC)
{
	View->SetFieldOfView(bInside ? XRaySearch::PocketAngle : XRaySearch::ViewAngle);
	FPostProcessSettings& P = View->PostProcessSettings;
	P.bOverride_AutoExposureMethod = P.bOverride_AutoExposureApplyPhysicalCameraExposure = bInside;
	P.bOverride_AutoExposureBias = true;
	P.AutoExposureBias = bInside ? 0.f : -0.6f; // the lamps of the arch are right beside him
	P.bOverride_AutoExposureSpeedUp = P.bOverride_AutoExposureSpeedDown = !bInside; // back outside the eye is there at once
	P.AutoExposureSpeedUp = P.AutoExposureSpeedDown = 20.f;
	if (bInside)
	{
		P.AutoExposureMethod = AEM_Manual; // the same at noon and in the evening
		P.AutoExposureApplyPhysicalCameraExposure = false;
		View->SetWorldLocationAndRotation(GetActorLocation() + XRaySearch::PocketSet, FRotator::ZeroRotator);
	}
	else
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
	}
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
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Who);
	if (!PC || !Tactile)
	{
		return;
	}
	const FRYTaskLogic* Logic = Rules();
	// He faces the guard; as soon as the detector is there he sees himself from outside
	const FVector To = IsValid(Guard) ? Guard->GetActorLocation() - Who->GetActorLocation() : Who->GetActorForwardVector();
	PC->SetControlRotation(FMath::RInterpTo(PC->GetControlRotation(), FRotator(0.0, To.Rotation().Yaw, 0.0), DeltaSeconds, 5.f));
	if (!Logic || !Pocket)
	{
		return;
	}
	const RYSearch::FLogic& L = static_cast<const RYSearch::FLogic&>(*Logic);
	if (L.IsInside() && L.Outcome == 0)
	{
		const int32 X = FMath::RoundToInt32(Hand.X * 100.0), Y = FMath::RoundToInt32(Hand.Y * 100.0);
		GrabAgain -= DeltaSeconds;
		if (bPressed && !L.bHeld && L.Phase != RYSearch::PhShut)
		{
			if (GrabAgain <= 0.f && FMath::Abs(Hand.X - L.GoodsX) < 0.5 && FMath::Abs(Hand.Y - L.GoodsY) < 0.5)
			{
				GrabAgain = 0.1f; // he came over it with the button down
				Tactile->LocalTaskInput(RYSearch::InGrab, X, Y);
			}
		}
		else if (L.bHeld)
		{
			Tactile->LocalTaskAim(RYSearch::InAim, X, Y);
		}
	}
	if (bInside != L.IsInside())
	{
		bInside = L.IsInside();
		if (PC->PlayerCameraManager)
		{
			PC->PlayerCameraManager->StartCameraFade(1.f, 0.f, 0.3f, FLinearColor::Black);
		}
	}
	TakeView(PC);
	ShowPocket(*Logic, DeltaSeconds);
}

void AXRaySearch::ShowPocket(const FRYTaskLogic& Logic, float DeltaSeconds)
{
	const RYSearch::FLogic& L = static_cast<const RYSearch::FLogic&>(Logic);
	Pocket->SetVisibility(bInside);
	PocketLight->SetVisibility(bInside);
	ScanLight->SetVisibility(bInside);
	const int32 Here = L.Loaded[L.Zone];
	Wrap->SetVisibility(bInside && Here > 1);
	if (!bInside)
	{
		for (UStaticMeshComponent* Piece : Goods)
		{
			Piece->SetVisibility(false);
		}
		return;
	}
	Shown = FMath::Vector2DInterpTo(Shown, FVector2D(L.GoodsX, L.GoodsY), DeltaSeconds, 30.f);
	const bool bLost = L.bLost[L.Zone];
	const double Size = L.Size() * XRaySearch::PocketUnit;
	const FVector Middle = InPocket(Shown.X, Shown.Y);
	const double Lean = (L.GoodsX - Shown.X) * 160.0; // it drags behind his fingers

	Wrap->SetWorldLocationAndRotation(Middle, FRotator(0.0, 0.0, Lean));
	Wrap->SetWorldScale3D(FVector(Size * 1.08));
	int32 Nth = 0;
	const int32 Seen = FMath::Min(Here, 5);
	for (int32 i = 0; i < Goods.Num(); ++i)
	{
		const bool bHere = L.ZoneOf(i) == L.Zone && Nth < Seen && !(bLost && L.In > 0.8);
		Goods[i]->SetVisibility(bHere);
		if (!bHere)
		{
			continue;
		}
		const FBoxSphereBounds Bounds = Goods[i]->GetStaticMesh()->GetBounds();
		const double Radius = Here > 1 ? Size * (Seen > 3 ? 0.46 : 0.54) : Size * 1.15;
		const double Scale = Radius / FMath::Max(0.1, Bounds.BoxExtent.GetMax());
		const double Around = UE_DOUBLE_TWO_PI * Nth / Seen + 0.5;
		const FVector Off = Here > 1 ? FVector(-1.5, FMath::Cos(Around) * 0.48, FMath::Sin(Around) * 0.20 + 0.52) * FVector(1.0, Size, Size) : FVector::ZeroVector;
		const FQuat Turn = FRotator(18.0, 35.0 + Nth * 65.0, Lean + Nth * 20.0).Quaternion();
		Goods[i]->SetWorldScale3D(FVector(Scale));
		Goods[i]->SetWorldLocationAndRotation(Middle + Off - Turn.RotateVector(Bounds.Origin * Scale), Turn);
		++Nth;
	}

	// The detector behind the cloth: green, the more red the longer it has them
	Red = FMath::FInterpTo(Red, bLost ? 1.f : L.bTouches ? 0.85f + 0.15f * static_cast<float>(L.Alarm) : 0.f, DeltaSeconds, 22.f);
	const FLinearColor Colour = FMath::Lerp(FLinearColor(0.10f, 1.f, 0.30f), FLinearColor(1.f, 0.05f, 0.02f), Red);
	const float Pulse = FMath::Lerp(1.35f, 1.f, FMath::Clamp(LampAge / 0.12f, 0.f, 1.f));
	const double X = L.LightX + (L.Phase == RYSearch::PhShut && !bLost ? L.Way * L.In * 2.0 : 0.0);
	if (UMaterialInstanceDynamic* M = Cast<UMaterialInstanceDynamic>(Pocket->GetMaterial(0)))
	{
		M->SetVectorParameterValue(TEXT("Scan"), FLinearColor(static_cast<float>(X * XRaySearch::PocketUnit), static_cast<float>(L.LightY * XRaySearch::PocketUnit), static_cast<float>(RYSearch::LightR * XRaySearch::PocketUnit), static_cast<float>(XRaySearch::PocketDeep)));
		M->SetVectorParameterValue(TEXT("ScanColor"), Colour * Pulse);
	}
	ScanLight->SetWorldLocation(InPocket(X, L.LightY, 8.0));
	ScanLight->SetLightColor(Colour);
}

void AXRaySearch::TactileLocalEnd(ACH_Prisoner* Who)
{
	APlayerController* PC = Who ? Cast<APlayerController>(Who->GetController()) : nullptr;
	GiveViewBack(PC);
	bMine = bInside = bPressed = false;
	TArray<USceneComponent*> Set = { Pocket, Wrap, PocketLight, ScanLight };
	Set.Append(Goods);
	for (USceneComponent* C : Set)
	{
		if (C)
		{
			C->DestroyComponent();
		}
	}
	Pocket = Wrap = nullptr;
	PocketLight = ScanLight = nullptr;
	Goods.Empty();
}

bool AXRaySearch::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	// Only signs, at the goods themselves: take them, away from the light. The ring round them is what is left before he has them
	Out.Title = INVTEXT("X-RAY ARAMASI");
	Out.bSigns = true;
	const RYSearch::FLogic* L = static_cast<const RYSearch::FLogic*>(Rules());
	if (!L || !bInside)
	{
		return true; // the guard comes (the alarm has said so), or the detector is on its way
	}
	auto Say = [&Out](const FText& Word, ERYTactileHudTone Tone)
	{
		Out.SignWord = Word;
		Out.SignTone = Tone;
	};
	Out.bSignAt = true;
	Out.SignAt = InPocket(Shown.X, Shown.Y);
	if (L->bLost[L->Zone])
	{
		Say(INVTEXT("Yakalandı!"), ERYTactileHudTone::Bad);
	}
	else if (L->Phase == RYSearch::PhShut)
	{
		Say(INVTEXT("Kurtardın"), ERYTactileHudTone::Good);
	}
	else
	{
		if (L->Alarm > 0.02)
		{
			Out.SignRing = static_cast<float>(1.0 - L->Alarm);
		}
		if (!L->bHeld)
		{
			Out.MouseSign = ERYMouseSign::Left;
			Out.bSignNow = L->bTouches;
			Say(L->bTaken ? INVTEXT("Tut") : INVTEXT("Basılı tut ve sürükle"), L->bTouches ? ERYTactileHudTone::Bad : ERYTactileHudTone::Neutral);
		}
		else if (L->bTouches)
		{
			Out.bSignNow = true;
			Say(INVTEXT("Kaçır!"), ERYTactileHudTone::Bad);
		}
		else if (L->Opened == 1)
		{
			Say(INVTEXT("Işıktan uzak tut"), ERYTactileHudTone::Good);
		}
	}
	return true;
}
