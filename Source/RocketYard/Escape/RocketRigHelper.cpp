// Rocket Yard - G-160: the lever at the side of the assembly rig
#include "Escape/RocketRigHelper.h"

#include "Animation/AnimMontage.h"
#include "Animation/AnimSequenceBase.h"
#include "Animation/RYCharacterAnimInstance.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Escape/RocketHush.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Tactile/RYTactileComponent.h"
#include "UObject/ConstructorHelpers.h"

namespace RocketLever
{
	// cm from the foot of the stand, +X towards the one who holds it, +Y to his left (Tools/Blender/build_rig_crew_g160.py)
	const FVector Pivot(0.f, 0.f, 58.f);
	const FVector Hook(-12.f, -22.f, 108.f);
	const FVector Grip(3.f, 0.f, 128.f);

	// degrees the arm leans over: at the start of a shift, just before it slips, and when it has
	constexpr float LeanFrom = 6.f, LeanTo = 21.f, LeanLost = 34.f;
	/** The hand has pulled it back after so many look units; more once it has slipped */
	constexpr float PullEnough = 5.f, PullLost = 7.f;
	/** Where the view of the one at the lever stands and what it looks at: the lever in front, the boards and the worker to the left */
	const FVector ViewFrom(94.f, 4.f, 153.f), ViewTo(-4.f, 14.f, 108.f);
	constexpr float ViewFov = 76.f;
	/** An empty pair of hands does not keep the lever for ever (seconds after a slip) */
	constexpr double GivesUp = 25.0;
	constexpr double ResendAfter = 0.4;
}

// ---------------------------------------------------------------------------------------------------------- the rules

void FRYLeverLogic::Steady(double Now, float Random, const FRocketCrewRow& Set)
{
	Lean = 0;
	bSlipped = false;
	Since = Now;
	NextShift = Now + FMath::Lerp(Set.ShiftMin, FMath::Max(Set.ShiftMin, Set.ShiftMax), Random);
}

void FRYLeverLogic::Take(double Now, float Random, const FRocketCrewRow& Set)
{
	bHeld = true;
	Steady(Now, Random, Set);
}

void FRYLeverLogic::Let()
{
	bHeld = false;
	Lean = 0;
	bSlipped = false;
}

bool FRYLeverLogic::Step(double Now, bool bLoaded, float Random, const FRocketCrewRow& Set)
{
	if (!bHeld)
	{
		return false;
	}
	if (Lean == 0)
	{
		if (!bLoaded)
		{
			NextShift = FMath::Max(NextShift, Now + Set.ShiftMin * 0.5); // nothing pulls at it
			return false;
		}
		if (Now < NextShift)
		{
			return false;
		}
		Lean = Random < 0.5f ? -1 : 1;
		++Serial;
		Since = Now;
		return true;
	}
	if (bSlipped)
	{
		return false; // it stays down until he pulls it back
	}
	if (!bLoaded)
	{
		Steady(Now, Random, Set);
		return true;
	}
	if (Now - Since >= Set.ShiftTime)
	{
		bSlipped = true;
		Since = Now;
		return true;
	}
	return false;
}

bool FRYLeverLogic::Pull(double Now, uint8 InSerial, int32 Way, float Random, const FRocketCrewRow& Set)
{
	if (!bHeld || Lean == 0 || InSerial != Serial || Way == 0)
	{
		return false;
	}
	if ((Way > 0) != (Lean > 0))
	{
		Steady(Now, Random, Set);
		return true;
	}
	if (bSlipped)
	{
		return false;
	}
	// with the load instead of against it: gone at once
	bSlipped = true;
	Since = Now;
	return true;
}

bool FRYLeverLogic::Unpack(int32 Choice, uint8& OutSerial, int32& OutWay)
{
	if (Choice < 0 || Choice > 511)
	{
		return false; // nothing a real client sends
	}
	OutSerial = static_cast<uint8>(Choice / 2);
	OutWay = Choice % 2 ? 1 : -1;
	return true;
}

// ---------------------------------------------------------------------------------------------------------- setting up

const FVector ARocketRigHelper::PlaceAtRig(13.f, -112.f, 0.f);

ARocketRigHelper::ARocketRigHelper()
{
	bReplicates = true;
	bAlwaysRelevant = true; // the worker's machine has to know who holds it
	SetReplicatingMovement(false);
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);

	auto Part = [this](const TCHAR* Name, const TCHAR* Asset, const FVector& Where, bool bSolid)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(RootComponent);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Tactile/%s.%s"), Asset, Asset)).Object);
		C->SetRelativeLocation(Where);
		C->SetCollisionProfileName(bSolid ? TEXT("BlockAll") : TEXT("NoCollision"));
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		return C;
	};
	LeverStand = Part(TEXT("LeverStand"), TEXT("SM_Rig_LeverStand"), FVector::ZeroVector, true);
	LeverArm = Part(TEXT("LeverArm"), TEXT("SM_Rig_LeverArm"), RocketLever::Pivot, false);
	LeverWeight = Part(TEXT("LeverWeight"), TEXT("SM_Rig_LeverWeight"), RocketLever::Hook, false);

	LeverBox = CreateDefaultSubobject<UBoxComponent>(TEXT("LeverBox"));
	LeverBox->SetupAttachment(RootComponent);
	LeverBox->SetRelativeLocation(FVector(10.f, -3.f, 92.f));
	LeverBox->SetBoxExtent(FVector(24.f, 27.f, 52.f));
	LeverBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	LeverBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	LeverBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	LeverBox->SetCanEverAffectNavigation(false);
}

void ARocketRigHelper::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARocketRigHelper, Lever);
}

void ARocketRigHelper::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (HasAuthority() && IsValid(Lever.Holder))
	{
		if (URYTactileComponent* Tactile = Lever.Holder->GetTactileComponent(); Tactile && Tactile->IsWorkingAt(this))
		{
			Tactile->ServerEndSession(ERYTactileEndReason::Interrupted);
		}
	}
	DropPose();
	Super::EndPlay(EndPlayReason);
}

ARocketSiteBase* ARocketRigHelper::Site() const
{
	return Cast<ARocketSiteBase>(GetOwner());
}

double ARocketRigHelper::ServerNow() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	return GS ? GS->GetServerWorldTimeSeconds() : World ? World->GetTimeSeconds() : 0.0;
}

bool ARocketRigHelper::IsFree() const
{
	const ARocketSiteBase* S = Site();
	return S && !Lever.Holder && !S->IsFinished() && !S->bHasLaunched;
}

bool ARocketRigHelper::HelpedWithin(double Seconds) const
{
	return Logic.Helps() || ServerNow() - LastHelped <= Seconds;
}

FVector ARocketRigHelper::TactileAnchor() const
{
	return GetActorTransform().TransformPosition(FVector(60.f, 0.f, 90.f)); // where he stands
}

// ---------------------------------------------------------------------------------------------------------- server

void ARocketRigHelper::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	// Who: an awake prisoner on his feet who works nowhere else
	if (!HasAuthority() || !Tactile || Prisoner->IsTased() || Prisoner->IsSeated() || Tactile->GetActiveStation())
	{
		return;
	}
	auto Tell = [PC](const FString& Text) { PC->Client_ShowStatusMessage(FText::FromString(Text), ENotifySeverity::Info); };
	if (!IsFree())
	{
		if (IsValid(Lever.Holder))
		{
			const APlayerState* Busy = Lever.Holder->GetPlayerState();
			Tell(FString::Printf(TEXT("Kolu %s tutuyor."), Busy ? *Busy->GetPlayerName() : TEXT("biri")));
		}
		return;
	}
	if (Prisoner->GetCarriedActor())
	{
		Tell(TEXT("Önce elindekini bırak."));
		return;
	}
	// How far: by the server's own measure
	if (FVector::Dist(Prisoner->GetActorLocation(), TactileAnchor()) > TactileRange())
	{
		Tell(TEXT("Kola biraz daha yaklaş."));
		return;
	}
	Logic.Take(ServerNow(), FMath::FRand(), FRocketCrewRow::Get());
	Publish(Prisoner);
	if (!Tactile->ServerBeginSession(this))
	{
		Logic.Let();
		Publish(nullptr);
	}
}

FText ARocketRigHelper::GetInteractPrompt_Implementation() const
{
	return IsFree() ? FText::FromString(TEXT("[E] Kola asıl")) : FText::GetEmpty();
}

void ARocketRigHelper::TactileServerChoice(APC_PrisonerController* PC, int32 Choice)
{
	// Who, how far and how often are checked by the tactile component; that he is the one who holds it, here
	uint8 Serial = 0;
	int32 Way = 0;
	if (!HasAuthority() || !PC || !Lever.Holder || PC->GetPawn() != Lever.Holder || !FRYLeverLogic::Unpack(Choice, Serial, Way))
	{
		return;
	}
	const bool bWasSlipped = Logic.bSlipped;
	if (Logic.Pull(ServerNow(), Serial, Way, FMath::FRand(), FRocketCrewRow::Get()))
	{
		if (Logic.bSlipped && !bWasSlipped && Site())
		{
			Site()->ServerNoise(FRocketCrewRow::Get().SlipNoise);
		}
		Publish(Lever.Holder);
	}
}

void ARocketRigHelper::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	if (HasAuthority() && Logic.bHeld)
	{
		Logic.Let();
		Publish(nullptr);
	}
}

void ARocketRigHelper::Publish(ACH_Prisoner* Holder)
{
	const FRocketLeverState Old = Lever;
	Lever.Holder = Holder;
	Lever.Lean = Logic.Lean;
	Lever.bSlipped = Logic.bSlipped;
	Lever.Serial = Logic.Serial;
	Lever.Since = ServerNow();
	OnRep_Lever(Old); // the listen-server host gets no OnRep
	ForceNetUpdate();
}

void ARocketRigHelper::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority() && Logic.bHeld)
	{
		const double Now = ServerNow();
		URYTactileComponent* Tactile = IsValid(Lever.Holder) ? Lever.Holder->GetTactileComponent() : nullptr;
		const ARocketSiteBase* S = Site();
		if (!Tactile || !Tactile->IsWorkingAt(this))
		{
			// he left the game, or his session ended somewhere else
			Logic.Let();
			Publish(nullptr);
		}
		else if (!S || S->IsFinished() || S->bHasLaunched || (Logic.bSlipped && Now - Logic.Since > RocketLever::GivesUp))
		{
			Tactile->ServerEndSession(ERYTactileEndReason::Finished);
		}
		else
		{
			if (Logic.Helps())
			{
				LastHelped = Now;
			}
			const bool bWasSlipped = Logic.bSlipped;
			if (Logic.Step(Now, S->IsRigWorkedAt() && !S->IsHushed(), FMath::FRand(), FRocketCrewRow::Get()))
			{
				if (Logic.bSlipped && !bWasSlipped)
				{
					Site()->ServerNoise(FRocketCrewRow::Get().SlipNoise);
				}
				Publish(Lever.Holder);
			}
		}
	}
	if (URYTactileFX::ShowsCosmetics(this))
	{
		UpdateLever(DeltaSeconds);
		PoseHolder();
	}
}

// ---------------------------------------------------------------------------------------------------------- every machine

void ARocketRigHelper::OnRep_Lever(const FRocketLeverState& Old)
{
	Hand = 0.f;
	SentAt = -10.0;
	if (!URYTactileFX::ShowsCosmetics(this) || (!HasAuthority() && GetGameTimeSinceCreation() < 1.f))
	{
		return;
	}
	const FVector Where = GetActorTransform().TransformPosition(RocketLever::Grip);
	ACH_Prisoner* Own = bMine ? Lever.Holder.Get() : nullptr;
	if (Lever.Holder != Old.Holder)
	{
		URYTactileFX::Sound(this, nullptr, Lever.Holder ? ERYProcSfx::Ratchet : ERYProcSfx::Click, Where, 0.6f, 0.7f);
		Tilt.Kick(Lever.Holder ? 40.f : -30.f);
	}
	else if (Lever.bSlipped && !Old.bSlipped)
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Where, 1.f, 0.7f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Squeak, Where, 0.5f, 0.6f);
		URYTactileFX::CameraKick(Own, FVector(-1.f, 1.6f * Lever.Lean, -0.8f), FRotator(0.f, 0.f, 1.6f * Lever.Lean));
		Swing.Kick(-160.f * Lever.Lean);
	}
	else if (Lever.Lean != 0 && Old.Lean == 0)
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Strain, Where, 0.9f, 0.85f);
		URYTactileFX::CameraKick(Own, FVector(0.f, 0.7f * Lever.Lean, 0.f), FRotator(0.f, 0.f, 0.7f * Lever.Lean));
		Swing.Kick(-90.f * Lever.Lean);
	}
	else if (Lever.Lean == 0 && Old.Lean != 0)
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Ratchet, Where, 0.7f, 1.f);
		URYTactileFX::CameraKick(Own, FVector(0.6f, 0.f, 0.f), FRotator(0.f, 0.f, -0.4f));
	}
}

void ARocketRigHelper::UpdateLever(float DeltaSeconds)
{
	using namespace RocketLever;
	float Goal = 0.f; // degrees to his right
	if (Lever.Lean != 0)
	{
		const float Part = static_cast<float>(FMath::Clamp((ServerNow() - Lever.Since) / FMath::Max(0.1f, FRocketCrewRow::Get().ShiftTime), 0.0, 1.0));
		Goal = Lever.Lean * (Lever.bSlipped ? LeanLost : FMath::Lerp(LeanFrom, LeanTo, Part * Part));
	}
	else if (!Lever.Holder)
	{
		Goal = -9.f; // hangs loose
	}
	if (bMine)
	{
		// his own hand is there at once: it gives as far as he has pulled, and only a little when there is nothing to pull against
		const float Enough = Lever.bSlipped ? PullLost : PullEnough;
		const float Done = FMath::Clamp(Hand / Enough, -1.f, 1.f);
		Goal += Lever.Lean != 0 && (Done > 0.f) != (Lever.Lean > 0) ? Done * FMath::Abs(Goal) * 0.8f : Done * 7.f;
	}
	const float Was = Tilt.Value, WasSwing = Swing.Value;
	Tilt.Update(Goal, DeltaSeconds, 3.2f, 0.45f);
	Swing.Update(-0.8f * Goal, DeltaSeconds, 1.1f, 0.14f);
	if (!FMath::IsNearlyEqual(Was, Tilt.Value, 0.01f))
	{
		LeverArm->SetRelativeRotation(FRotator(0.f, 0.f, -Tilt.Value)); // a negative roll leans to his right
	}
	if (!FMath::IsNearlyEqual(WasSwing, Swing.Value, 0.01f))
	{
		LeverWeight->SetRelativeRotation(FRotator(0.f, 0.f, -Swing.Value));
	}
}

void ARocketRigHelper::DropPose()
{
	const ACH_Prisoner* Old = Posed.Get();
	UAnimInstance* Anim = Old && Old->GetMesh() ? Old->GetMesh()->GetAnimInstance() : nullptr;
	if (UAnimMontage* Montage = Pose.Get(); Montage && Anim)
	{
		Anim->Montage_Stop(0.25f, Montage);
	}
	Posed = nullptr;
	Pose = nullptr;
}

void ARocketRigHelper::PoseHolder()
{
	ACH_Prisoner* Who = IsValid(Lever.Holder) && !Lever.Holder->IsTased() ? Lever.Holder.Get() : nullptr;
	if (Posed.Get() != Who)
	{
		DropPose();
		Posed = Who;
		NextPose = 0.0;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	URYCharacterAnimInstance* Anim = Who && Who->GetMesh() ? Cast<URYCharacterAnimInstance>(Who->GetMesh()->GetAnimInstance()) : nullptr;
	if (!Anim || Now < NextPose || (Pose.IsValid() && Anim->Montage_IsPlaying(Pose.Get())))
	{
		return;
	}
	NextPose = Now + 0.5; // another movement took the slot: not again in every frame
	static TWeakObjectPtr<UAnimSequenceBase> Brace; // braced against something heavy, a loop of 4 s (G-73)
	if (!Brace.IsValid())
	{
		Brace = LoadObject<UAnimSequenceBase>(nullptr, TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Push_Brace.Anim_Prisoner_V3_Push_Brace"));
	}
	if (Brace.IsValid())
	{
		Pose = Anim->PlaySlotAnimationAsDynamicMontage(Brace.Get(), URYCharacterAnimInstance::UpperBodySlotName, 0.25f, 0.25f, 1.f, 1000);
	}
}

// ---------------------------------------------------------------------------------------------------------- the holder's own machine

void ARocketRigHelper::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	bMine = true;
	Hand = 0.f;
	SentAt = -10.0;
	// his body turns to the lever, the others see it
	if (AController* C = Prisoner ? Prisoner->GetController() : nullptr)
	{
		const FVector To = GetActorTransform().TransformPosition(RocketLever::Grip) - Prisoner->GetPawnViewLocation();
		C->SetControlRotation(FRotator(-6.f, To.Rotation().Yaw, 0.f));
	}
}

void ARocketRigHelper::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	bMine = false;
	Hand = 0.f;
}

bool ARocketRigHelper::TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move)
{
	Hand += static_cast<float>(Move.X);
	return true;
}

void ARocketRigHelper::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	using namespace RocketLever;
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	if (!Tactile)
	{
		return;
	}
	const float Enough = Lever.bSlipped ? PullLost : PullEnough;
	Hand = FMath::Clamp(Hand, -Enough * 1.2f, Enough * 1.2f);
	const double Now = GetWorld()->GetTimeSeconds();
	if (Lever.Lean != 0 && FMath::Abs(Hand) >= Enough && Now - SentAt > ResendAfter)
	{
		// only which way he pulled; whether that was right the server knows
		SentAt = Now;
		Tactile->LocalSendChoice(this, FRYLeverLogic::Pack(Lever.Serial, Hand > 0.f ? 1 : -1));
	}
	Hand = FMath::FInterpTo(Hand, 0.f, DeltaSeconds, Lever.Lean != 0 ? 1.2f : 7.f);

	if (Lever.Lean != 0 && !Lever.bSlipped)
	{
		URYTactileFX::CameraTremor(Prisoner, 0.18f);
	}
	const FTransform& T = GetActorTransform();
	const FVector From = T.TransformPosition(ViewFrom);
	FRotator Look = (T.TransformPosition(ViewTo) - From).Rotation();
	Look.Roll = Tilt.Value * 0.12f;
	Tactile->LocalHoldCloseUp(From, Look, ViewFov);
}

bool ARocketRigHelper::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	Out.bThin = true;
	const ARocketSiteBase* S = Site();
	const TCHAR* Status = TEXT("Yük dengede");
	const TCHAR* Way = TEXT("Kayınca ters yöne çek");
	if (S && S->IsHushed())
	{
		Status = TEXT("Sus! Kıpırdama.");
		Out.StatusTone = ERYTactileHudTone::Warn;
	}
	else if (Lever.Lean != 0)
	{
		Status = Lever.bSlipped ? TEXT("Kol kaçtı! Geri çek.") : Lever.Lean > 0 ? TEXT("Yük sağa kayıyor!") : TEXT("Yük sola kayıyor!");
		Way = Lever.Lean > 0 ? TEXT("Sola çek") : TEXT("Sağa çek");
		Out.StatusTone = Lever.bSlipped ? ERYTactileHudTone::Bad : ERYTactileHudTone::Warn;
	}
	else if (S && S->IsRigWorkedAt())
	{
		Out.StatusTone = ERYTactileHudTone::Good;
	}
	Out.Status = FText::FromString(Status);
	Out.Controls.Emplace(FText::FromString(TEXT("Mouse")), FText::FromString(Way), Lever.Lean != 0);
	Out.Controls.Emplace(FText::FromString(TEXT("E")), FText::FromString(TEXT("Bırak")));
	return true;
}
