#include "Activities/ClubRing.h"
#include "Activities/ClubStage.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "Animation/ABP_ClubPerformer.h"
#include "Animation/AnimMontage.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYLookTypes.h"
#include "Core/RYUseKeys.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Avatar.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_SeaJunk.h"
#include "Player/COMP_Stamina.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandPoses.h"
#include "Player/RYHandRig.h"
#include "Player/RYImpactCameraShake.h"
#include "Sound/SoundAttenuation.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"

namespace RingLocal
{
	TArray<TWeakObjectPtr<AClubRing>> All;

	/** As Tools/Blender/build_club_ring_g363.py builds it (cm): the ropes from the middle, how deep posts and ropes sink, the saloon's floor under the podium */
	constexpr double Ropes = 142.0;
	constexpr double Sink = 140.0;
	constexpr double Floor = -32.2;
	constexpr double PodiumRadius = 135.0;
	/** The side of the steps; the others follow every 60 degrees */
	constexpr float FirstSide = -39.f;
	/** The stand with the gong */
	constexpr float StandYaw = 66.f;
	constexpr double StandFar = 198.0;
	constexpr double GongHeight = 166.0;
	/** Where the two begin, on a line between two posts */
	constexpr float RedYaw = -129.f;
	constexpr double CornerFar = 92.0;
	/** How far from the middle Dayi's feet go */
	constexpr double DayiFar = 98.0;
	/** The ropes begin to come out / are up; when they go down again after the match */
	constexpr float UpFrom = 1.6f, UpTo = 3.4f, DownFrom = 3.4f, DownTo = 5.f;
	/** The dancer goes into the ring with the card, and out */
	constexpr float CardOut = 4.3f;
	constexpr float ThrownSeconds = 0.75f;
	constexpr double RefereeSpeed = 175.0;

	FVector Dir(float Yaw) { return FRotator(0.f, Yaw, 0.f).Vector(); }
	float SideYaw(int32 Rope) { return FirstSide - 60.f * Rope; }
	float Smooth(float From, float To, float T) { return FMath::SmoothStep(From, To, T); }

	template <typename T>
	T* Load(const FString& Path)
	{
		return FPackageName::DoesPackageExist(Path) ? LoadObject<T>(nullptr, *(Path + TEXT(".") + FPackageName::GetShortName(Path))) : nullptr;
	}

	void Tell(const APawn* Who, const FString& Text, ENotifySeverity Severity = ENotifySeverity::Info)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}

	/** Wrist, fingers and thumb's side of a hand as the skeleton is drawn: how the glove sits on it, and the length from the wrist to the middle knuckle */
	FTransform GloveFrame(const FVector& Wrist, const FVector& Middle, const FVector& Index, const FVector& Pinky, int32 Hand, double Size)
	{
		const FVector Fingers = (Middle - Wrist).GetSafeNormal();
		const FVector Thumb = (Index - Pinky) * (Hand == FRYHandRig::Left ? -1.0 : 1.0);
		const FQuat Turn = FRotationMatrix::MakeFromZX(Fingers, Thumb).ToQuat();
		// The bones run along the back of the hand: the glove's middle lies a little towards the palm, over the closed fingers
		return FTransform(Turn, Wrist + Turn.GetAxisY() * (3.5 * Size), FVector(Hand == FRYHandRig::Left ? -Size : Size, Size, Size));
	}
}

AClubRing::AClubRing()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(20.f);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork; // the gloves follow the hands of this frame

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;
	const auto Art = [](const TCHAR* Name) { return RingLocal::Load<UStaticMesh>(FString(TEXT("/Game/Art/Ships/Club/SM_ClubRing_")) + Name); };
	const auto Mesh = [this](const FString& Name, UStaticMesh* Asset, USceneComponent* Parent, bool bShadow = false)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(*Name);
		C->SetupAttachment(Parent);
		C->SetStaticMesh(Asset);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetCastShadow(bShadow);
		C->SetCullDistance(4000.f);
		return C;
	};
	BaseMesh = Mesh(TEXT("RingBase"), Art(TEXT("Base")), Root);
	PostsMesh = Mesh(TEXT("RingPosts"), Art(TEXT("Posts")), Root, true);
	for (int32 i = 0; i < 6; ++i)
	{
		RopeMeshes.Add(Mesh(FString::Printf(TEXT("Rope_%d"), i), Art(TEXT("Rope")), Root));
		UBoxComponent* Block = CreateDefaultSubobject<UBoxComponent>(*FString::Printf(TEXT("RopeBlock_%d"), i));
		Block->SetupAttachment(Root);
		Block->SetBoxExtent(FVector(5.0, 90.0, 105.0));
		Block->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Block->SetCollisionResponseToAllChannels(ECR_Ignore);
		Block->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
		Block->SetGenerateOverlapEvents(false);
		Block->SetCanEverAffectNavigation(false);
		Block->CanCharacterStepUpOn = ECB_No;
		RopeBlocks.Add(Block);
	}
	StandRoot = CreateDefaultSubobject<USceneComponent>(TEXT("StandRoot"));
	StandRoot->SetupAttachment(Root);
	StandMesh = Mesh(TEXT("Stand"), Art(TEXT("Stand")), StandRoot, true);
	GongMesh = Mesh(TEXT("Gong"), Art(TEXT("Gong")), StandRoot);
	GongMesh->SetRelativeLocation(FVector(0.0, 0.0, RingLocal::GongHeight));
	for (int32 i = 0; i < 4; ++i)
	{
		const bool bRed = i < 2;
		const double Beside = (i % 2 ? 33.0 : 20.0) * (bRed ? 1.0 : -1.0);
		UStaticMeshComponent* Lamp = Mesh(FString::Printf(TEXT("Lamp_%d"), i), Art(bRed ? TEXT("Lamp_Red") : TEXT("Lamp_Blue")), StandRoot);
		Lamp->SetRelativeLocation(FVector(0.0, Beside, 174.0));
		Lamp->SetVisibility(false);
		Lamps.Add(Lamp);
		// Upside down by their laces on the hooks
		UStaticMeshComponent* Hung = Mesh(FString::Printf(TEXT("HungGlove_%d"), i), Art(bRed ? TEXT("Glove_Red") : TEXT("Glove_Blue")), StandRoot);
		Hung->SetRelativeTransform(FTransform(FRotator(0.f, i % 2 ? 90.f : -90.f, 180.f), FVector(6.0, (i % 2 ? 30.0 : 16.0) * (bRed ? 1.0 : -1.0), 154.0), FVector(i % 2 ? -1.0 : 1.0, 1.0, 1.0)));
		HungGloves.Add(Hung);
		Gloves.Add(Mesh(FString::Printf(TEXT("Glove_%d"), i), Art(bRed ? TEXT("Glove_Red") : TEXT("Glove_Blue")), Root, true));
		Gloves[i]->SetVisibility(false);
		Gloves[i]->SetUsingAbsoluteLocation(true);
		Gloves[i]->SetUsingAbsoluteRotation(true);
	}
	for (int32 i = 0; i < 8; ++i)
	{
		Stars.Add(Mesh(FString::Printf(TEXT("Star_%d"), i), Art(TEXT("Star")), Root));
		Stars[i]->SetVisibility(false);
	}
	Cards = { Art(TEXT("Card_1")), Art(TEXT("Card_2")), Art(TEXT("Card_3")) };
	CardMesh = Mesh(TEXT("Card"), Cards[0], Root);
	CardMesh->SetVisibility(false);

	StandBox = CreateDefaultSubobject<UBoxComponent>(TEXT("StandBox"));
	StandBox->SetupAttachment(StandRoot);
	StandBox->SetRelativeLocation(FVector(0.0, 0.0, 110.0));
	StandBox->SetBoxExtent(FVector(26.0, 48.0, 78.0));
	StandBox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	StandBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	StandBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	StandBox->SetGenerateOverlapEvents(false);
	StandBox->SetCanEverAffectNavigation(false);
	const auto Capsule = [this](const TCHAR* Name, USceneComponent* Parent, float Radius)
	{
		UCapsuleComponent* C = CreateDefaultSubobject<UCapsuleComponent>(Name);
		C->SetupAttachment(Parent);
		C->SetCapsuleSize(Radius, 92.f);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCollisionResponseToAllChannels(ECR_Ignore);
		C->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
		C->SetGenerateOverlapEvents(false);
		C->SetCanEverAffectNavigation(false);
		C->CanCharacterStepUpOn = ECB_No;
		return C;
	};
	StandBlock = Capsule(TEXT("StandBlock"), StandRoot, 16.f);
	StandBlock->SetRelativeLocation(FVector(0.0, 0.0, 92.0));
	DayiBlock = Capsule(TEXT("DayiBlock"), Root, 30.f);

	RulesTable = RingLocal::Load<UDataTable>(TEXT("/Game/Data/DT_ClubRing"));
	for (const TCHAR* Name : { TEXT("Box_Guard"), TEXT("Box_PunchL"), TEXT("Box_PunchR"), TEXT("Box_Stance"), TEXT("Box_Block"), TEXT("Box_Count"), TEXT("HitReact"), TEXT("Tased_Fall"), TEXT("Tased_Loop"), TEXT("Tased_GetUp"), TEXT("Idle") })
	{
		Clips.Add(FName(Name), RingLocal::Load<UAnimSequence>(FString(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_")) + Name));
	}
	Clips.Add(TEXT("Card"), RingLocal::Load<UAnimSequence>(TEXT("/Game/Art/Characters/G50/Anim_Club_Dancer_Card")));
	Clips.Add(TEXT("CardWalk"), RingLocal::Load<UAnimSequence>(TEXT("/Game/Art/Characters/G50/Anim_Club_Dancer_CardWalk")));
	for (const TCHAR* Name : { TEXT("Gym/SFX_Gym_Punch_01"), TEXT("Gym/SFX_Gym_Punch_02"), TEXT("Gym/SFX_Gym_Punch_03"), TEXT("Gym/SFX_Gym_Whoosh"), TEXT("Gym/SFX_Gym_Thud_01"), TEXT("Gym/SFX_Gym_Chain_01"), TEXT("Club/SFX_Club_Gong") })
	{
		Sounds.Add(FName(*FPaths::GetCleanFilename(FString(Name))), RingLocal::Load<USoundBase>(FString(TEXT("/Game/Audio/")) + Name));
	}
}

void AClubRing::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AClubRing, Stage);
	DOREPLIFETIME(AClubRing, Match);
	DOREPLIFETIME(AClubRing, Dayi);
	DOREPLIFETIME(AClubRing, Pot);
}

AClubRing* AClubRing::SpawnFor(AClubStage* InStage)
{
	if (!InStage || !InStage->HasAuthority() || Get(InStage))
	{
		return Get(InStage);
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AClubRing* Ring = InStage->GetWorld()->SpawnActor<AClubRing>(AClubRing::StaticClass(), InStage->GetActorTransform(), Params);
	if (Ring)
	{
		Ring->Stage = InStage;
		Ring->GoAboard();
		Ring->ForceNetUpdate();
	}
	return Ring;
}

void AClubRing::BeginPlay()
{
	Super::BeginPlay();
	RingLocal::All.AddUnique(this);
	GoAboard();
}

void AClubRing::EndPlay(const EEndPlayReason::Type Reason)
{
	RingLocal::All.RemoveAll([this](const TWeakObjectPtr<AClubRing>& R) { return !R.IsValid() || R.Get() == this; });
	Super::EndPlay(Reason);
}

AClubRing* AClubRing::Get(const UObject* WorldContext)
{
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	for (const TWeakObjectPtr<AClubRing>& R : RingLocal::All)
	{
		if (R.IsValid() && R->GetWorld() == World)
		{
			return R.Get();
		}
	}
	return nullptr;
}

bool AClubRing::IsFighter(const ACH_Prisoner* Prisoner)
{
	const AClubRing* Ring = Prisoner ? Get(Prisoner) : nullptr;
	return Ring && Ring->SideOf(Prisoner) != INDEX_NONE;
}

int32 AClubRing::SideOf(const ACH_Prisoner* Prisoner) const
{
	return !Prisoner || Match.Phase == ERYRingPhase::Idle ? INDEX_NONE : Match.Red.Who == Prisoner ? 0 : Match.Blue.Who == Prisoner ? 1 : INDEX_NONE;
}

const FRYClubRingRow& AClubRing::Rules() const
{
	static const FRYClubRingRow Usual;
	const FRYClubRingRow* Row = RulesTable ? RulesTable->FindRow<FRYClubRingRow>(TEXT("Ring"), TEXT("ClubRing"), false) : nullptr;
	return Row ? *Row : Usual;
}

double AClubRing::Now() const
{
	const AGameStateBase* GS = GetWorld()->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
}

float AClubRing::PhaseAge() const
{
	return static_cast<float>(FMath::Max(0.0, Now() - Match.Since));
}

FVector AClubRing::Podium() const
{
	return Stage->Podium;
}

bool AClubRing::GoAboard()
{
	if (bAboard)
	{
		return true;
	}
	if (!IsValid(Stage) || !Stage->Fit || !IsValid(Stage->Boat))
	{
		return false; // a client: the stage is not aboard yet
	}
	const FVector Mid = Podium();
	BaseMesh->SetRelativeLocation(Mid);
	for (int32 i = 0; i < 6; ++i)
	{
		const float Yaw = RingLocal::SideYaw(i);
		RopeBlocks[i]->SetRelativeLocationAndRotation(Mid + RingLocal::Dir(Yaw) * (RingLocal::Ropes + 5.0) + FVector(0.0, 0.0, 105.0), FRotator(0.f, Yaw, 0.f));
	}
	StandRoot->SetRelativeLocationAndRotation(Mid + RingLocal::Dir(RingLocal::StandYaw) * RingLocal::StandFar + FVector(0.0, 0.0, RingLocal::Floor), FRotator(0.f, RingLocal::StandYaw + 180.f, 0.f));
	StandBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	StandBlock->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	bAboard = true;
	UpdateRing(0.f);
	Stage->Boat->Voyage->AddPassenger(this, FTransform::Identity);
	return true;
}

float AClubRing::RingUp() const
{
	switch (Match.Phase)
	{
	case ERYRingPhase::Idle:
	case ERYRingPhase::Waiting: return 0.f;
	case ERYRingPhase::Ready:   return RingLocal::Smooth(RingLocal::UpFrom, RingLocal::UpTo, PhaseAge());
	case ERYRingPhase::Win:     return 1.f - RingLocal::Smooth(RingLocal::DownFrom, RingLocal::DownTo, PhaseAge());
	default:                    return 1.f;
	}
}

bool AClubRing::IsUpAndClosed() const
{
	return IsRunning() && !(Match.Phase == ERYRingPhase::Ready && PhaseAge() < RingLocal::UpFrom) && !(Match.Phase == ERYRingPhase::Win && PhaseAge() > RingLocal::DownFrom);
}

void AClubRing::PlaySound(FName Name, const FVector& At, float Volume, float Pitch) const
{
	if (const TObjectPtr<USoundBase>* Sound = Sounds.Find(Name); Sound && *Sound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, *Sound, At, FRotator::ZeroRotator, Volume, Pitch, 0.f, Stage ? Stage->CloseSounds : nullptr);
	}
}

FVector AClubRing::PlaceOf(int32 Side) const
{
	const ACH_Prisoner* Who = SideOf(Side).Who;
	return IsValid(Who) ? GetActorTransform().InverseTransformPosition(Who->GetActorLocation() - FVector(0.0, 0.0, Who->GetSimpleCollisionHalfHeight())) : FVector(Dayi.At);
}

// =====================================================================================================================
// Server: the match
// =====================================================================================================================

void AClubRing::Interact_Implementation(AController* Interactor)
{
	// The use key of UCOMP_PrisonerInteraction: who and how far (his look at the stand) are checked there. How often: once in half a second.
	ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (!HasAuthority() || !Prisoner || !bAboard || !Stage->IsOpen())
	{
		return;
	}
	const double Clock = GetWorld()->GetTimeSeconds();
	double& Next = NextUse.FindOrAdd(Prisoner, 0.0);
	if (Clock < Next)
	{
		return;
	}
	Next = Clock + 0.5;
	if (IsRunning())
	{
		if (SideOf(Prisoner) == INDEX_NONE)
		{
			Stage->ServerToss(Prisoner);
		}
		return;
	}
	TakeGloves(Prisoner);
}

void AClubRing::TakeGloves(ACH_Prisoner* Prisoner)
{
	const bool bSecond = Match.Phase == ERYRingPhase::Waiting;
	const bool bMine = bSecond && Match.Red.Who == Prisoner;
	if (!bMine && (!Stage->CanUseClub(Prisoner) || Prisoner->IsSeated() || AClubStage::DrinkOf(Prisoner)))
	{
		RingLocal::Tell(Prisoner, TEXT("Önce ellerini boşalt."));
		return;
	}
	if (bSecond && Stage->GetMoment().Step != FClubMoment::EStep::Dancing)
	{
		RingLocal::Tell(Prisoner, TEXT("Sahne değişiyor, birazdan."));
		return;
	}
	if (bMine)
	{
		Begin(true);
		return;
	}
	if (Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	if (bSecond)
	{
		Match.Blue.Who = Prisoner;
		Begin(false);
		return;
	}
	Match = FRYRingMatch();
	Match.Red.Who = Prisoner;
	SetPhase(ERYRingPhase::Waiting);
}

void AClubRing::SetPhase(ERYRingPhase Phase)
{
	Match.Phase = Phase;
	Match.Since = Now();
	ForceNetUpdate();
}

void AClubRing::Begin(bool bAgainstDayi)
{
	Match.bDayi = bAgainstDayi;
	Match.Round = 1;
	Pot = 0;
	RoundClock = 0.f;
	bPlaced = false;
	for (int32 i = 0; i < 2; ++i)
	{
		DizzyNow[i] = 0.f;
		Falls[i] = 0;
		NextPunch[i] = 0.0;
	}
	Dayi = FRYRingDayi();
	Dayi.At = FVector3f(Podium() - RingLocal::Dir(RingLocal::RedYaw) * RingLocal::CornerFar);
	Dayi.Yaw = RingLocal::RedYaw;
	Stage->BillsThrown = 0; // the podium has to be free
	Stage->OnRep_Bills();
	Stage->ForceNetUpdate();
	SetPhase(ERYRingPhase::Ready);
}

void AClubRing::AddToPot(int32 Coins)
{
	Pot += Coins;
	ForceNetUpdate();
}

void AClubRing::PutInCorners()
{
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const float Yaw = RingLocal::RedYaw + 180.f * Side;
		const FVector At = Podium() + RingLocal::Dir(Yaw) * RingLocal::CornerFar;
		ACH_Prisoner* Who = SideOf(Side).Who;
		if (!IsValid(Who))
		{
			Dayi.At = FVector3f(At);
			Dayi.Yaw = Yaw + 180.f;
			DayiSpeedNow = FVector::ZeroVector;
			DayiDoes(ERYRingMove::Stand);
			continue;
		}
		if (Who->bIsTased)
		{
			Who->TaseStunTimer = FMath::Min(Who->TaseStunTimer, 0.01f);
		}
		const FTransform& Hull = GetActorTransform();
		const FRotator Face(0.f, Hull.Rotator().Yaw + Yaw + 180.f, 0.f);
		Who->TeleportTo(Hull.TransformPosition(At) + FVector(0.0, 0.0, Who->GetSimpleCollisionHalfHeight() + 4.0), Face, false, true);
		if (UCharacterMovementComponent* Move = Who->GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
		if (APlayerController* PC = Cast<APlayerController>(Who->GetController()))
		{
			PC->SetControlRotation(Face);
			PC->ClientSetRotation(Face);
		}
		Who->ForceNetUpdate();
	}
}

void AClubRing::ClearPodium()
{
	// Whoever stands on the podium and has no business there goes down to the floor beside it, never into somebody or something
	const FTransform& Hull = GetActorTransform();
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		ACH_Prisoner* Who = *It;
		const float Half = Who->GetSimpleCollisionHalfHeight();
		const FVector From = Hull.InverseTransformPosition(Who->GetActorLocation() - FVector(0.0, 0.0, Half)) - Podium();
		if (Who->IsAdminSpectating() || Who->IsSeated() || From.Size2D() > RingLocal::Ropes + 30.0 || From.Z < -60.0 || From.Z > 170.0 || (IsRunning() && SideOf(Who) != INDEX_NONE))
		{
			continue;
		}
		const float Out = static_cast<float>(From.Rotation().Yaw);
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(ClubRingClear), false, Who);
		for (int32 i = 0; i < 24; ++i)
		{
			const float Yaw = Out + (i % 2 ? -1.f : 1.f) * 15.f * ((i + 1) / 2);
			const FVector At = Hull.TransformPosition(Podium() + RingLocal::Dir(Yaw) * 225.0 + FVector(0.0, 0.0, RingLocal::Floor + 5.0)) + FVector(0.0, 0.0, Half);
			if (!GetWorld()->OverlapBlockingTestByChannel(At, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(34.f, Half), Params) && Who->TeleportTo(At, Who->GetActorRotation(), false, true))
			{
				break;
			}
		}
	}
}

bool AClubRing::IsStillThere(const ACH_Prisoner* Prisoner) const
{
	return IsValid(Prisoner) && !Prisoner->IsHandsUp() && !Prisoner->IsSeated() && !Prisoner->IsAdminSpectating() && !Prisoner->GetCarriedActor()
		&& FVector::Dist2D(Prisoner->GetActorLocation(), GetActorTransform().TransformPosition(Podium())) < 620.0
		&& FMath::Abs(Prisoner->GetActorLocation().Z - GetActorTransform().TransformPosition(Podium()).Z) < 230.0;
}

void AClubRing::ServerTick(float DeltaSeconds)
{
	const bool bOpen = Stage->IsOpen();
	if (bOpen != bWasOpen)
	{
		bWasOpen = bOpen;
		PaidTonight.Reset(); // a new night
		NextUse.Reset();
	}
	if (Match.Phase == ERYRingPhase::Idle)
	{
		return;
	}
	if (!bOpen)
	{
		Finish(); // the ship sails
		return;
	}
	const FRYClubRingRow& R = Rules();
	const float Age = PhaseAge();
	for (int32 Side = 0; Side < 2; ++Side)
	{
		ACH_Prisoner* Who = SideOf(Side).Who;
		if ((Side == 1 && (Match.bDayi || Match.Phase == ERYRingPhase::Waiting)) || Match.Phase == ERYRingPhase::Win)
		{
			continue;
		}
		if (!IsStillThere(Who))
		{
			if (Match.Phase == ERYRingPhase::Waiting)
			{
				Finish();
			}
			else
			{
				MatchOver(Side);
			}
			return;
		}
		if (Who->GetEquippedToolSlot() != 0)
		{
			Who->GetToolsComponent()->Server_EquipToolSlot(0); // his fists are in the gloves
		}
	}
	if (IsRunning() && Match.Phase != ERYRingPhase::Win && bPlaced)
	{
		ClearPodium();
	}

	switch (Match.Phase)
	{
	case ERYRingPhase::Ready:
		if (!bPlaced && Age >= RingLocal::UpFrom - 0.15f)
		{
			bPlaced = true;
			ClearPodium();
			PutInCorners();
		}
		if (Age >= R.ReadySeconds)
		{
			SetPhase(ERYRingPhase::Fight);
			DayiNext = GetWorld()->GetTimeSeconds() + 1.0;
		}
		break;

	case ERYRingPhase::Fight:
	{
		RoundClock += DeltaSeconds;
		for (int32 Side = 0; Side < 2; ++Side)
		{
			FRYRingSide& S = SideOf(Side);
			DizzyNow[Side] = FMath::Max(0.f, DizzyNow[Side] - R.DizzyFades * DeltaSeconds);
			S.Dizzy = static_cast<uint8>(FMath::RoundToInt(100.f * FMath::Min(1.f, DizzyNow[Side])));
			const FVector At = PlaceOf(Side) - Podium();
			if (S.Who && (At.Z < -14.0 || At.Size2D() > RingLocal::Ropes + 10.0))
			{
				RoundOver(Side); // however he got out
				return;
			}
		}
		if (Match.bDayi)
		{
			DayiTick(DeltaSeconds);
		}
		if (Match.Phase == ERYRingPhase::Fight && RoundClock >= R.RoundSeconds)
		{
			if (Match.Red.Dizzy == Match.Blue.Dizzy)
			{
				RoundClock -= 15.f;
			}
			else
			{
				RoundOver(Match.Red.Dizzy > Match.Blue.Dizzy ? 0 : 1);
			}
		}
		break;
	}

	case ERYRingPhase::Count:
		if (Match.bDayi)
		{
			DayiTick(DeltaSeconds);
		}
		if (Match.Phase == ERYRingPhase::Count && PhaseAge() >= R.CountSeconds)
		{
			RoundOver(Match.Loser);
		}
		break;

	case ERYRingPhase::RoundEnd:
		if (Match.bDayi)
		{
			DayiTick(DeltaSeconds);
		}
		if (Age >= R.RoundEndSeconds)
		{
			++Match.Round;
			Match.Loser = 255;
			Match.OpenRope = 255;
			RoundClock = 0.f;
			for (int32 i = 0; i < 2; ++i)
			{
				DizzyNow[i] = 0.f;
				SideOf(i).Dizzy = SideOf(i).GetUp = 0;
				SideOf(i).bGuard = false;
			}
			PutInCorners();
			SetPhase(ERYRingPhase::Card);
		}
		break;

	case ERYRingPhase::Card:
		if (Age >= R.CardSeconds)
		{
			SetPhase(ERYRingPhase::Fight);
			DayiNext = GetWorld()->GetTimeSeconds() + 0.8;
		}
		break;

	case ERYRingPhase::Win:
		if (Age >= R.WinSeconds)
		{
			Finish();
		}
		break;

	default:
		break;
	}
}

void AClubRing::ServerKey(ACH_Prisoner* Prisoner, ERYRingKey Key)
{
	// Who: only a fighter, for himself. How far: from his place and view as the server has them, when the fist lands (Land). How often: PunchCooldown for a
	// punch, 14 a second for getting up; covering himself costs nothing and does nothing twice.
	const int32 Side = SideOf(Prisoner);
	if (!HasAuthority() || Side == INDEX_NONE || !IsRunning())
	{
		return;
	}
	const FRYClubRingRow& R = Rules();
	const double Clock = GetWorld()->GetTimeSeconds();
	FRYRingSide& Me = SideOf(Side);
	if (Key == ERYRingKey::GuardOn || Key == ERYRingKey::GuardOff)
	{
		const bool bOn = Key == ERYRingKey::GuardOn && !Prisoner->IsTased();
		if (Me.bGuard != bOn)
		{
			Me.bGuard = bOn;
			ForceNetUpdate();
		}
		return;
	}
	if (Match.Phase == ERYRingPhase::Count && Match.Loser == Side)
	{
		if (Clock >= NextPress && PhaseAge() > 0.5f)
		{
			NextPress = Clock + 0.07;
			const int32 Needed = R.GetUpPresses + R.GetUpMore * FMath::Max(0, Falls[Side] - 1);
			Me.GetUp = static_cast<uint8>(FMath::Clamp(100 * ++Presses / FMath::Max(1, Needed), 0, 100));
			if (Presses >= Needed)
			{
				GetsUp(Side);
			}
		}
		return;
	}
	UCOMP_Stamina* Energy = Prisoner->GetStaminaComponent();
	if (Match.Phase != ERYRingPhase::Fight || Prisoner->IsTased() || Prisoner->IsGettingUp() || Me.bGuard || Clock < NextPunch[Side] || (Energy && !Energy->TryExert(R.PunchEnergy)))
	{
		return;
	}
	NextPunch[Side] = Clock + R.PunchCooldown * 0.9;
	Multicast_Fx(Key == ERYRingKey::PunchLeft ? ERYRingFx::PunchLeft : ERYRingFx::PunchRight, static_cast<uint8>(Side), Prisoner->GetActorLocation());
	if (Match.bDayi && Dayi.Move == ERYRingMove::Stand && FMath::FRand() < R.DayiGuards)
	{
		DayiDoes(ERYRingMove::Guard);
	}
	FTimerHandle Lands;
	GetWorldTimerManager().SetTimer(Lands, FTimerDelegate::CreateWeakLambda(this, [this, Side]() { Land(Side); }), FMath::Max(0.02f, R.PunchDelay), false);
}

void AClubRing::Land(int32 Side)
{
	const ACH_Prisoner* Who = SideOf(Side).Who;
	if (Match.Phase != ERYRingPhase::Fight || !IsValid(Who) || Who->IsTased())
	{
		return;
	}
	const FRYClubRingRow& R = Rules();
	const FVector To = (PlaceOf(1 - Side) - PlaceOf(Side)) * FVector(1.0, 1.0, 0.0);
	const float View = Who->GetControlRotation().Yaw - GetActorRotation().Yaw;
	if (To.Size2D() <= R.PunchReach && FMath::Abs(FMath::FindDeltaAngleDegrees(View, static_cast<float>(To.Rotation().Yaw))) <= R.PunchCone)
	{
		HitSide(1 - Side, To.GetSafeNormal2D(), 1.f);
	}
}

int32 AClubRing::RopeBehind(const FVector& OnHull, const FVector& Direction) const
{
	int32 Best = INDEX_NONE;
	double Most = RingLocal::Ropes - 58.0;
	for (int32 i = 0; i < 6; ++i)
	{
		const FVector Out = RingLocal::Dir(RingLocal::SideYaw(i));
		const double Far = (OnHull - Podium()) | Out;
		if (Far > Most && (Direction | Out) > 0.55)
		{
			Most = Far;
			Best = i;
		}
	}
	return Best;
}

void AClubRing::HitSide(int32 Side, const FVector& Direction, float Strength)
{
	const FRYClubRingRow& R = Rules();
	ACH_Prisoner* Who = SideOf(Side).Who;
	const bool bIsDayi = !Who;
	if (bIsDayi ? Dayi.Move == ERYRingMove::Down || Dayi.Move == ERYRingMove::GetUp || Dayi.Move == ERYRingMove::Over || Dayi.Move == ERYRingMove::Lying : Who->IsTased() || Who->IsGettingUp())
	{
		return;
	}
	const FVector At = PlaceOf(Side);
	const float Faces = bIsDayi ? Dayi.Yaw : Who->GetControlRotation().Yaw - GetActorRotation().Yaw;
	const bool bGuards = (bIsDayi ? Dayi.Move == ERYRingMove::Guard : SideOf(Side).bGuard)
		&& FMath::Abs(FMath::FindDeltaAngleDegrees(Faces, static_cast<float>((-Direction).Rotation().Yaw))) < 75.f;
	DizzyNow[Side] += (bGuards ? R.GuardDizzy : R.HitDizzy) * Strength * FMath::FRandRange(0.85f, 1.15f);
	const float Dizzy = FMath::Min(1.f, DizzyNow[Side]);
	SideOf(Side).Dizzy = static_cast<uint8>(FMath::RoundToInt(100.f * Dizzy));
	const double Push = (R.Push + R.PushDizzy * Dizzy) * (bGuards ? 0.45 : 1.0);
	Multicast_Fx(bGuards ? ERYRingFx::Block : ERYRingFx::Hit, static_cast<uint8>(Side), GetActorTransform().TransformPosition(At + FVector(0.0, 0.0, 150.0) - Direction * 18.0));
	if (!bGuards && Dizzy >= R.OverRopesDizzy)
	{
		if (const int32 Rope = RopeBehind(At, Direction); Rope != INDEX_NONE)
		{
			ThrowOver(Side, Rope);
			return;
		}
	}
	if (!bGuards && Dizzy >= 1.f)
	{
		KnockDown(Side);
		return;
	}
	if (bIsDayi)
	{
		DayiSpeedNow += Direction * Push;
		if (!bGuards)
		{
			DayiDoes(ERYRingMove::Hit);
		}
	}
	else
	{
		Who->LaunchCharacter(GetActorTransform().TransformVectorNoScale(Direction) * Push + FVector(0.0, 0.0, bGuards ? 20.0 : 70.0), true, false);
	}
	ForceNetUpdate();
}

void AClubRing::KnockDown(int32 Side)
{
	++Falls[Side];
	Presses = 0;
	SideOf(Side).GetUp = 0;
	SideOf(Side).bGuard = false;
	Match.Loser = static_cast<uint8>(Side);
	Multicast_Fx(ERYRingFx::Fall, static_cast<uint8>(Side), GetActorTransform().TransformPosition(PlaceOf(Side)));
	if (ACH_Prisoner* Who = SideOf(Side).Who)
	{
		Who->StartKnockdown(Rules().CountSeconds + 2.5f);
		Who->bFlung = true;
	}
	else
	{
		DayiDoes(ERYRingMove::Down);
		bDayiGetsUp = FMath::FRand() < Rules().DayiGetsUp * FMath::Pow(0.5f, static_cast<float>(Falls[Side] - 1));
		DayiUpAt = GetWorld()->GetTimeSeconds() + FMath::FRandRange(3.2f, FMath::Max(3.4f, Rules().CountSeconds - 1.6f));
	}
	SetPhase(ERYRingPhase::Count);
}

void AClubRing::GetsUp(int32 Side)
{
	DizzyNow[Side] = Rules().DizzyAfter;
	SideOf(Side).Dizzy = static_cast<uint8>(100.f * DizzyNow[Side]);
	SideOf(Side).GetUp = 0;
	Match.Loser = 255;
	if (ACH_Prisoner* Who = SideOf(Side).Who)
	{
		Who->TaseStunTimer = FMath::Min(Who->TaseStunTimer, 1.2f);
	}
	else
	{
		DayiDoes(ERYRingMove::GetUp);
	}
	SetPhase(ERYRingPhase::Fight);
}

void AClubRing::ThrowOver(int32 Side, int32 Rope)
{
	const FVector Out = RingLocal::Dir(RingLocal::SideYaw(Rope));
	Match.OpenRope = static_cast<uint8>(Rope);
	RopeBlocks[Rope]->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Multicast_Fx(ERYRingFx::Over, static_cast<uint8>(Side), GetActorTransform().TransformPosition(Podium() + Out * RingLocal::Ropes + FVector(0.0, 0.0, 80.0)));
	if (ACH_Prisoner* Who = SideOf(Side).Who)
	{
		Who->GetSeaJunk()->Fling(GetActorTransform().TransformVectorNoScale(Out) * 250.0 + FVector(0.0, 0.0, 430.0), 2.8f, TEXT("İplerin üstünden uçtun!"));
	}
	else
	{
		DayiSpeedNow = Out * 190.0;
		DayiDoes(ERYRingMove::Over);
	}
	RoundOver(Side);
}

void AClubRing::RoundOver(int32 LoserSide)
{
	Match.Loser = static_cast<uint8>(LoserSide);
	FRYRingSide& Winner = SideOf(1 - LoserSide);
	++Winner.Wins;
	Match.Red.bGuard = Match.Blue.bGuard = false;
	if (ACH_Prisoner* Who = SideOf(LoserSide).Who; IsValid(Who) && Who->IsTased())
	{
		Who->TaseStunTimer = FMath::Min(Who->TaseStunTimer, 2.6f);
	}
	if (Winner.Wins >= Rules().WinsNeeded)
	{
		MatchOver(LoserSide);
		return;
	}
	SetPhase(ERYRingPhase::RoundEnd);
}

void AClubRing::MatchOver(int32 LoserSide)
{
	Match.Loser = static_cast<uint8>(LoserSide);
	ACH_Prisoner* Winner = SideOf(1 - LoserSide).Who;
	ACH_Prisoner* Lost = SideOf(LoserSide).Who;
	if (IsValid(Winner))
	{
		int32 Prize = 0;
		if (Match.bDayi && !PaidTonight.Contains(Winner))
		{
			PaidTonight.Add(Winner);
			Prize = Rules().DayiPrize;
		}
		const int32 All = Pot + Prize;
		if (All > 0)
		{
			Winner->GetStashComponent()->AddPersonalCoins(All);
		}
		RingLocal::Tell(Winner, All > 0 ? FString::Printf(TEXT("Maçı kazandın! +$%d"), All) : FString(TEXT("Maçı kazandın!")), ENotifySeverity::Success);
	}
	RingLocal::Tell(Lost, Match.bDayi && Pot > 0 ? TEXT("Maçı kaybettin, kasedeki para Dayı'nın.") : TEXT("Maçı kaybettin."), ENotifySeverity::Warning);
	Match.Red.bGuard = Match.Blue.bGuard = false;
	SetPhase(ERYRingPhase::Win);
}

void AClubRing::Finish()
{
	const bool bRan = IsRunning();
	Match = FRYRingMatch();
	Match.Since = Now();
	Pot = 0;
	if (bRan)
	{
		Stage->BillsThrown = 0;
		Stage->OnRep_Bills();
		Stage->Unpaid = 0.f;
		Stage->Act.bBored = false;
		Stage->Act.bChange = false;
		Stage->Act.Since = Now();
		Stage->ForceNetUpdate();
		if (Stage->IsOpen())
		{
			ClearPodium(); // the stage is hers again
		}
	}
	ForceNetUpdate();
}

// ---- Dayi in the ring

void AClubRing::DayiDoes(ERYRingMove Move)
{
	Dayi.Move = Move;
	Dayi.Since = Now();
	bDayiLanded = false;
	ForceNetUpdate();
}

void AClubRing::DayiTick(float DeltaSeconds)
{
	const FRYClubRingRow& R = Rules();
	const double Clock = GetWorld()->GetTimeSeconds();
	const float Age = static_cast<float>(Now() - Dayi.Since);
	FVector At(Dayi.At);
	const FVector To = (PlaceOf(0) - At) * FVector(1.0, 1.0, 0.0);
	const double Far = To.Size2D();
	const FVector Ahead = To.GetSafeNormal2D();
	if (Dayi.Move == ERYRingMove::Over)
	{
		At += DayiSpeedNow * DeltaSeconds;
		const float T = FMath::Clamp(Age / RingLocal::ThrownSeconds, 0.f, 1.f);
		At.Z = Podium().Z + FMath::Lerp(0.0, RingLocal::Floor, static_cast<double>(T * T)) + 85.0 * FMath::Sin(UE_PI * T);
		if (T >= 1.f)
		{
			DayiSpeedNow = FVector::ZeroVector;
			DayiDoes(ERYRingMove::Lying);
		}
		Dayi.At = FVector3f(At);
		return;
	}
	const bool bOnFeet = Dayi.Move != ERYRingMove::Down && Dayi.Move != ERYRingMove::GetUp && Dayi.Move != ERYRingMove::Lying;
	if (bOnFeet && Match.Phase == ERYRingPhase::Fight)
	{
		Dayi.Yaw = static_cast<float>(FMath::FixedTurn(Dayi.Yaw, To.Rotation().Yaw, 260.f * DeltaSeconds));
	}
	switch (Dayi.Move)
	{
	case ERYRingMove::PunchLeft:
	case ERYRingMove::PunchRight:
		if (!bDayiLanded && Age >= R.DayiWindup)
		{
			bDayiLanded = true;
			if (Match.Phase == ERYRingPhase::Fight && Far <= R.PunchReach - 6.f && FMath::Abs(FMath::FindDeltaAngleDegrees(Dayi.Yaw, static_cast<float>(To.Rotation().Yaw))) <= R.PunchCone)
			{
				HitSide(0, Ahead, R.DayiStrength);
			}
		}
		if (Age >= R.DayiWindup + 0.35f)
		{
			DayiDoes(ERYRingMove::Stand);
			DayiNext = Clock + FMath::FRandRange(R.DayiRest.X, R.DayiRest.Y) * (FMath::FRand() < 0.25f ? 0.2 : 1.0); // now and then two in a row
		}
		break;
	case ERYRingMove::Hit:
	case ERYRingMove::Guard:
		if (Age >= (Dayi.Move == ERYRingMove::Hit ? 0.35f : 0.85f))
		{
			DayiDoes(ERYRingMove::Stand);
		}
		break;
	case ERYRingMove::Down:
		if (Match.Phase == ERYRingPhase::Count && bDayiGetsUp && Clock >= DayiUpAt)
		{
			GetsUp(1);
		}
		break;
	case ERYRingMove::GetUp:
		if (Age >= 1.2f)
		{
			DayiDoes(ERYRingMove::Stand);
			DayiNext = Clock + 0.8;
		}
		break;
	default:
		break;
	}
	if (Dayi.Move == ERYRingMove::Stand && Match.Phase == ERYRingPhase::Fight)
	{
		if (FMath::FRand() < DeltaSeconds * 0.35f)
		{
			DayiCircle = -DayiCircle;
		}
		const FVector Beside(-Ahead.Y, Ahead.X, 0.0);
		// Dizzy he backs off a little
		const double Wanted = DizzyNow[1] > 0.6f ? 135.0 : 100.0;
		const FVector Way = Ahead * FMath::Clamp((Far - Wanted) / 25.0, -1.0, 1.0) + Beside * (0.45 * DayiCircle);
		At += Way.GetClampedToMaxSize(1.0) * (R.DayiSpeed * DeltaSeconds);
		if (Clock >= DayiNext && Far < R.PunchReach - 8.f && !SideOf(0).Who->IsTased() && !SideOf(0).Who->IsGettingUp())
		{
			DayiDoes(FMath::RandBool() ? ERYRingMove::PunchLeft : ERYRingMove::PunchRight);
		}
	}
	At += DayiSpeedNow * DeltaSeconds;
	DayiSpeedNow *= FMath::Exp(-5.0 * DeltaSeconds);
	if (Dayi.Move != ERYRingMove::Lying)
	{
		FVector From = (At - Podium()) * FVector(1.0, 1.0, 0.0);
		if (const double D = (PlaceOf(0) - At).Size2D(); D < 68.0 && bOnFeet && Match.Phase == ERYRingPhase::Fight)
		{
			From -= Ahead * (68.0 - D); // never into him
		}
		for (int32 i = 0; i < 6; ++i)
		{
			const FVector Out = RingLocal::Dir(RingLocal::SideYaw(i));
			From -= Out * FMath::Max(0.0, (From | Out) - RingLocal::DayiFar);
		}
		At = Podium() + From;
	}
	Dayi.At = FVector3f(At);
}

// =====================================================================================================================
// The fighter's own machine
// =====================================================================================================================

bool AClubRing::HandleClick(ACH_Prisoner* Prisoner)
{
	AClubRing* Ring = Get(Prisoner);
	const int32 Side = Ring ? Ring->SideOf(Prisoner) : INDEX_NONE;
	if (Side == INDEX_NONE)
	{
		return false;
	}
	const double Clock = Ring->GetWorld()->GetTimeSeconds();
	UCOMP_PrisonerInteraction* Keys = Prisoner->GetInteractionComponent();
	if (Ring->Match.Phase == ERYRingPhase::Count && Ring->Match.Loser == Side)
	{
		if (Clock >= Ring->LocalNextPunch)
		{
			Ring->LocalNextPunch = Clock + 0.075;
			Keys->Server_ClubRing(ERYRingKey::PunchLeft);
		}
		return true;
	}
	const UCOMP_Stamina* Energy = Prisoner->GetStaminaComponent();
	if (Ring->Match.Phase != ERYRingPhase::Fight || Prisoner->IsTased() || Prisoner->IsGettingUp() || Ring->bLocalGuard || Clock < Ring->LocalNextPunch || (Energy && !Energy->CanSwing()))
	{
		return true; // the gloves do nothing else
	}
	Ring->LocalNextPunch = Clock + Ring->Rules().PunchCooldown;
	Ring->bNextLeft = !Ring->bNextLeft;
	Ring->PunchAt[Side] = Clock;
	Ring->bPunchLeft[Side] = Ring->bNextLeft;
	Ring->PlaySound(TEXT("SFX_Gym_Whoosh"), Prisoner->GetPawnViewLocation(), 0.35f, FMath::FRandRange(1.1f, 1.3f));
	Keys->Server_ClubRing(Ring->bNextLeft ? ERYRingKey::PunchLeft : ERYRingKey::PunchRight);
	return true;
}

bool AClubRing::HandleGuard(ACH_Prisoner* Prisoner, bool bOn)
{
	AClubRing* Ring = Get(Prisoner);
	if (!Ring || (Ring->SideOf(Prisoner) == INDEX_NONE && !Ring->bLocalGuard))
	{
		return false;
	}
	bOn = bOn && Ring->IsRunning() && !Prisoner->IsTased();
	if (Ring->bLocalGuard != bOn)
	{
		Ring->bLocalGuard = bOn;
		Prisoner->GetInteractionComponent()->Server_ClubRing(bOn ? ERYRingKey::GuardOn : ERYRingKey::GuardOff);
	}
	return true;
}

FText AClubRing::HandsPrompt(const ACH_Prisoner* Prisoner, float& OutProgress)
{
	const AClubRing* Ring = Get(Prisoner);
	const int32 Side = Ring ? Ring->SideOf(Prisoner) : INDEX_NONE;
	if (Side == INDEX_NONE)
	{
		return FText::GetEmpty();
	}
	const FRYRingMatch& M = Ring->Match;
	switch (M.Phase)
	{
	case ERYRingPhase::Waiting:
		return FText::FromString(TEXT("Rakip bekleniyor"));
	case ERYRingPhase::Fight:
		return Prisoner->IsTased() ? FText::GetEmpty() : FText::FromString(TEXT("[SOL TIK] Yumruk   -   [SAĞ TIK] Basılı Tut: Gard"));
	case ERYRingPhase::Count:
	{
		const int32 Left = FMath::Max(0, FMath::CeilToInt(Ring->Rules().CountSeconds - Ring->PhaseAge()));
		if (M.Loser != Side)
		{
			return FText::FromString(FString::Printf(TEXT("Yerde! Sayıyor: %d"), Left));
		}
		OutProgress = FMath::Max(0.02f, M.Loser == 0 ? M.Red.GetUp / 100.f : M.Blue.GetUp / 100.f);
		return FText::FromString(FString::Printf(TEXT("[SOL TIK] Kalkmak İçin Hızlı Bas! (%d)"), Left));
	}
	default:
		return FText::GetEmpty();
	}
}

FText AClubRing::GetInteractPrompt_Implementation() const
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const ACH_Prisoner* Me = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!Me || !bAboard || !Stage->IsOpen())
	{
		return FText::GetEmpty();
	}
	if (IsRunning())
	{
		return SideOf(Me) != INDEX_NONE ? FText::GetEmpty() : RYUseKeys::Line(ERYUse::Use, FString::Printf(TEXT("Kaseye Para At ($%d)"), Rules().PotToss));
	}
	return RYUseKeys::Line(ERYUse::Use, SideOf(Me) == 0 ? TEXT("Dayıyla Dövüş") : Match.Phase == ERYRingPhase::Waiting ? TEXT("Eldiven Al, Maçı Başlat") : TEXT("Eldiven Al"));
}

ERYHandGesture AClubRing::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return IsRunning() ? ERYHandGesture::Throw : ERYHandGesture::Grab;
}

// =====================================================================================================================
// Looks
// =====================================================================================================================

void AClubRing::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!GoAboard())
	{
		return;
	}
	if (HasAuthority())
	{
		ServerTick(DeltaSeconds);
	}
	// What stops whom is the same on every machine
	const bool bClosed = IsUpAndClosed();
	for (int32 i = 0; i < 6; ++i)
	{
		const ECollisionEnabled::Type Wanted = bClosed && Match.OpenRope != i ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
		if (RopeBlocks[i]->GetCollisionEnabled() != Wanted)
		{
			RopeBlocks[i]->SetCollisionEnabled(Wanted);
		}
	}
	const bool bDayiStands = IsRunning() && Match.bDayi && Match.Phase == ERYRingPhase::Fight && Dayi.Move <= ERYRingMove::Hit;
	DayiBlock->SetRelativeLocation(FVector(Dayi.At) + FVector(0.0, 0.0, 92.0));
	if ((DayiBlock->GetCollisionEnabled() != ECollisionEnabled::NoCollision) != bDayiStands)
	{
		DayiBlock->SetCollisionEnabled(bDayiStands ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	}
	const bool bDancerInside = !IsRunning() || (Match.Phase == ERYRingPhase::Card && PhaseAge() > 0.2f);
	if ((Stage->StageBlock->GetCollisionEnabled() != ECollisionEnabled::NoCollision) != bDancerInside)
	{
		Stage->StageBlock->SetCollisionEnabled(bDancerInside ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	}

	if (bLocalGuard)
	{
		const APlayerController* PC = GetWorld()->GetFirstPlayerController();
		ACH_Prisoner* Me = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
		if (!Me || SideOf(Me) == INDEX_NONE || !IsRunning() || Me->IsTased())
		{
			bLocalGuard = false; // the server has forgotten it too
			if (Me && SideOf(Me) != INDEX_NONE)
			{
				Me->GetInteractionComponent()->Server_ClubRing(ERYRingKey::GuardOff);
			}
		}
	}
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	if (!bShownOnce || Match.Phase != ShownPhase)
	{
		OnPhase(ShownPhase);
		ShownPhase = Match.Phase;
		bShownOnce = true;
	}
	UpdateRing(DeltaSeconds);
	UpdateGloves(DeltaSeconds);
	UpdateStars();
	UpdateFighterClips();
}

void AClubRing::OnPhase(ERYRingPhase From)
{
	const FVector Gong = GongMesh->GetComponentLocation();
	const bool bStrike = (Match.Phase == ERYRingPhase::Fight && From != ERYRingPhase::Count) || Match.Phase == ERYRingPhase::RoundEnd || Match.Phase == ERYRingPhase::Win;
	if (bStrike && bShownOnce)
	{
		GongAt = GetWorld()->GetTimeSeconds();
		PlaySound(TEXT("SFX_Club_Gong"), Gong, 0.8f);
	}
	if (!bShownOnce)
	{
		return;
	}
	const FVector Mid = GetActorTransform().TransformPosition(Podium() + FVector(0.0, 0.0, 120.0));
	if (Match.Phase == ERYRingPhase::Ready)
	{
		PlaySound(TEXT("SFX_Gym_Chain_01"), Mid, 0.7f, 0.8f);
		Stage->PlayAt(Stage->DrumRollSound, Mid, 0.8f);
	}
	else if (Match.Phase == ERYRingPhase::RoundEnd || Match.Phase == ERYRingPhase::Win)
	{
		Stage->PlayAt(Match.bDayi && Match.Loser == 0 && Match.Phase == ERYRingPhase::Win ? Stage->BooSound : Stage->CheerSound, Mid, 0.9f);
	}
}

void AClubRing::UpdateRing(float DeltaSeconds)
{
	const FVector Mid = Podium();
	const float Up = RingUp(), Age = PhaseAge();
	PostsMesh->SetRelativeLocation(Mid - FVector(0.0, 0.0, RingLocal::Sink * (1.f - Up)));
	for (int32 i = 0; i < 6; ++i)
	{
		RopeKick[i] *= FMath::Exp(-5.f * DeltaSeconds);
		float Down = RingLocal::Sink * (1.f - Up);
		if (i == 0) // the side of the steps lets Dayi and the dancer through
		{
			if (Match.Phase == ERYRingPhase::Ready && Match.bDayi)
			{
				Down = RingLocal::Sink * (1.f - RingLocal::Smooth(FMath::Max(3.f, Rules().ReadySeconds - 1.2f), Rules().ReadySeconds - 0.2f, Age));
			}
			else if (Match.Phase == ERYRingPhase::Card)
			{
				Down = 98.f * (RingLocal::Smooth(0.f, 0.6f, Age) - RingLocal::Smooth(Rules().CardSeconds - 0.8f, Rules().CardSeconds - 0.1f, Age));
			}
		}
		if (Match.OpenRope == i)
		{
			Down += 30.f * FMath::Exp(-1.6f * Age); // pressed down as he flies over them
		}
		const float Yaw = RingLocal::SideYaw(i);
		const float Swing = RopeKick[i] * FMath::Cos(22.f * GetWorld()->GetTimeSeconds());
		RopeMeshes[i]->SetRelativeLocationAndRotation(Mid + RingLocal::Dir(Yaw) * (RingLocal::Ropes + Swing) - FVector(0.0, 0.0, Down), FRotator(0.f, Yaw, 0.f));
	}
	const float Since = static_cast<float>(GetWorld()->GetTimeSeconds() - GongAt);
	GongMesh->SetRelativeRotation(FRotator(Since < 6.f ? 13.f * FMath::Sin(8.f * Since) * FMath::Exp(-0.9f * Since) : 0.f, 0.f, 0.f));
	for (int32 i = 0; i < 4; ++i)
	{
		const bool bRed = i < 2;
		Lamps[i]->SetVisibility(IsRunning() && (bRed ? Match.Red.Wins : Match.Blue.Wins) > i % 2);
		HungGloves[i]->SetVisibility(!(bRed ? Match.Phase != ERYRingPhase::Idle : IsRunning()));
	}
}

// ---- the dancer and the referee

void AClubRing::Route(FWalker& Walker, EPlace To) const
{
	const TArray<FVector>& P = Stage->Fit->StagePath;
	const int32 Aside = FMath::Min(4, P.Num() - 1);
	const FVector Mid = Podium();
	// The way round the ring from the steps to the gong
	TArray<FVector> Arc;
	const FVector Start = P[Aside] - Mid;
	const float From = static_cast<float>(Start.Rotation().Yaw), End = RingLocal::StandYaw - 24.f;
	const float Turn = FMath::FindDeltaAngleDegrees(From, End);
	for (int32 i = 1; i <= 6; ++i)
	{
		Arc.Add(Mid + RingLocal::Dir(From + Turn * i / 6.f) * FMath::Lerp(Start.Size2D(), 208.0, i / 6.0) + FVector(0.0, 0.0, Start.Z));
	}
	int32 Nearest = 0;
	bool bOnArc = false;
	double Best = UE_BIG_NUMBER;
	for (int32 i = 0; i < P.Num(); ++i)
	{
		if (const double D = FVector::DistSquared(P[i], Walker.At); D < Best)
		{
			Best = D;
			Nearest = i;
		}
	}
	for (int32 i = 0; i < Arc.Num(); ++i)
	{
		if (const double D = FVector::DistSquared(Arc[i], Walker.At); D < Best)
		{
			Best = D;
			Nearest = i;
			bOnArc = true;
		}
	}
	Walker.To = To;
	Walker.Way.Reset();
	if (To == EPlace::Gong && bOnArc)
	{
		for (int32 i = Nearest; i < Arc.Num(); ++i) { Walker.Way.Add(Arc[i]); }
		return;
	}
	if (bOnArc)
	{
		for (int32 i = Nearest; i >= 0; --i) { Walker.Way.Add(Arc[i]); }
		Nearest = Aside;
	}
	const int32 Goal = To == EPlace::Curtain ? P.Num() - 1 : To == EPlace::Centre || To == EPlace::Corner ? 0 : Aside;
	for (int32 i = Nearest; ; i += Goal > i ? 1 : -1)
	{
		Walker.Way.Add(P[i]);
		if (i == Goal) { break; }
	}
	if (To == EPlace::Gong) { Walker.Way.Append(Arc); }
	if (To == EPlace::Corner) { Walker.Way.Add(Mid - RingLocal::Dir(RingLocal::RedYaw) * RingLocal::CornerFar); }
}

bool AClubRing::Walk(FWalker& Walker, float Speed, float DeltaSeconds) const
{
	double Step = Speed * DeltaSeconds;
	while (Walker.Way.Num() > 0 && Step > 0.0)
	{
		const FVector To = Walker.Way[0] - Walker.At;
		const double Far = To.Size();
		if (To.Size2D() > 2.0)
		{
			Walker.Yaw = FMath::FixedTurn(Walker.Yaw, static_cast<float>(To.Rotation().Yaw), 420.f * DeltaSeconds);
		}
		if (Far <= Step)
		{
			Walker.At = Walker.Way[0];
			Walker.Way.RemoveAt(0);
			Step -= Far;
		}
		else
		{
			Walker.At += To * (Step / Far);
			Step = 0.0;
		}
	}
	return Walker.Way.Num() > 0;
}

UAnimSequence* AClubRing::ClipOf(FName Name) const
{
	const TObjectPtr<UAnimSequence>* Clip = Clips.Find(Name);
	return Clip ? Clip->Get() : nullptr;
}

void AClubRing::PlayClip(int32 Body, UAnimSequence* Clip, float Time, bool bLoop, float Blend) const
{
	if (UABP_ClubPerformer* Anim = Cast<UABP_ClubPerformer>(Stage->Bodies[Body]->GetAnimInstance()); Anim && Clip)
	{
		Anim->Show(Clip, Time, bLoop, Blend);
	}
}

void AClubRing::ShowBody(int32 Body, const FVector& At, float Yaw, bool bSee) const
{
	USkeletalMeshComponent* Mesh = Stage->Bodies[Body];
	if (Mesh->IsVisible() != bSee)
	{
		Mesh->SetVisibility(bSee);
		if (UCOMP_Avatar* Avatar = UCOMP_Avatar::Of(Mesh))
		{
			Avatar->SyncWithLeader();
		}
	}
	Mesh->SetRelativeLocationAndRotation(At, FRotator(0.f, Yaw - 90.f, 0.f));
}

void AClubRing::UpdateBodies(float DeltaSeconds)
{
	// From the stage's tick, before the bodies. Only a picture: nothing of it decides anything
	const TArray<FVector>& P = Stage->Fit->StagePath;
	const float Age = PhaseAge();
	const double Clock = GetWorld()->GetTimeSeconds();
	const bool bDancerActs = Stage->Act.Who == EClubPerformer::Dancer;
	for (int32 i = 0; i < 2; ++i)
	{
		FWalker& W = Walkers[i];
		if (W.To == EPlace::Nowhere)
		{
			const bool bActs = (i == 0) == bDancerActs;
			W.At = bActs ? P[0] : P.Last();
			W.Yaw = Stage->ShownYaw;
			W.To = bActs ? EPlace::Centre : EPlace::Curtain;
			W.Way.Reset();
			WalkTime[i] = 0.f;
		}
	}
	const bool bAfter = Match.Phase == ERYRingPhase::Win && Age > RingLocal::DownFrom + 0.5f;

	// ---- she
	{
		FWalker& W = Walkers[0];
		const bool bInside = Match.Phase == ERYRingPhase::Card && Age < RingLocal::CardOut;
		const EPlace To = bAfter ? (bDancerActs ? EPlace::Centre : EPlace::Curtain) : bInside ? EPlace::Centre : EPlace::Aside;
		if (W.To != To)
		{
			Route(W, To);
			WalkTime[0] = 0.f;
		}
		const bool bCard = Match.Phase == ERYRingPhase::Card;
		const bool bWalks = Walk(W, (bCard ? 1.2f : 1.f) * Stage->WalkSpeed.X, DeltaSeconds);
		if (bMoved[0] != bWalks)
		{
			bMoved[0] = bWalks;
			WalkTime[0] = 0.f;
		}
		WalkTime[0] += DeltaSeconds;
		if (!bWalks)
		{
			const FVector ToMid = Podium() - W.At;
			const float Wanted = W.To == EPlace::Centre ? Stage->Fit->StageYaw + (bCard ? 110.f * FMath::Sin(WalkTime[0] * 1.6f) : 0.f) : static_cast<float>(ToMid.Rotation().Yaw);
			W.Yaw = FMath::FixedTurn(W.Yaw, Wanted, 260.f * DeltaSeconds);
		}
		ShowBody(0, W.At, W.Yaw, bWalks || W.To != EPlace::Curtain);
		UAnimSequence* CardWalk = ClipOf(TEXT("CardWalk"));
		UAnimSequence* Card = ClipOf(TEXT("Card"));
		const bool bHolds = bCard && CardWalk && Card && Age < Rules().CardSeconds - 0.3f;
		if (bWalks)
		{
			PlayClip(0, bHolds ? CardWalk : Stage->WalkClips[0].Get(), WalkTime[0], true, 0.25f);
		}
		else if (bHolds)
		{
			PlayClip(0, Card, WalkTime[0], true, 0.25f);
		}
		else
		{
			PlayClip(0, Stage->DanceClips[0], static_cast<float>(FMath::Fmod(Clock, 3600.0)) * 0.5f / 0.6f, true, 0.35f);
		}
		const USkeletalMeshComponent* Body = Stage->Bodies[0];
		CardMesh->SetVisibility(bHolds && Body->IsVisible());
		if (bHolds)
		{
			if (UStaticMesh* Shown = Cards[FMath::Clamp(static_cast<int32>(Match.Round) - 1, 0, 2)]; CardMesh->GetStaticMesh() != Shown)
			{
				CardMesh->SetStaticMesh(Shown);
			}
			const FVector L = Body->GetSocketLocation(TEXT("LeftHand")), R = Body->GetSocketLocation(TEXT("RightHand"));
			const FVector Across = (R - L).GetSafeNormal();
			const FVector Front = Body->GetComponentQuat().GetAxisY();
			CardMesh->SetWorldLocationAndRotation((L + R) * 0.5 + FVector(0.0, 0.0, 20.5) + Front * 4.0, FRotationMatrix::MakeFromXZ(Front - Across * (Front | Across), FVector::UpVector).ToQuat());
		}
	}

	// ---- Dayi
	{
		FWalker& W = Walkers[1];
		const bool bBoxes = Match.bDayi && Match.Phase != ERYRingPhase::Ready && !bAfter;
		if (bBoxes)
		{
			// Where the server has him; the steps between two messages are smoothed
			const FVector Goal(Dayi.At);
			const FVector Was = ShownDayi;
			const bool bFar = FVector::Dist(ShownDayi, Goal) > 260.0;
			ShownDayi = bFar && Dayi.Move != ERYRingMove::Stand ? Goal : FMath::VInterpTo(ShownDayi, Goal, DeltaSeconds, 14.f);
			if (Match.Phase == ERYRingPhase::Card)
			{
				ShownDayi = FMath::VInterpConstantTo(Was, Goal, DeltaSeconds, 260.f);
			}
			ShownDayiYaw = FMath::FixedTurn(ShownDayiYaw, Dayi.Yaw, 480.f * DeltaSeconds);
			const float Speed = DeltaSeconds > 0.f ? static_cast<float>((ShownDayi - Was).Size2D() / DeltaSeconds) : 0.f;
			W.At = ShownDayi;
			W.Yaw = ShownDayiYaw;
			W.To = EPlace::Corner;
			W.Way.Reset();
			ShowBody(1, ShownDayi, ShownDayiYaw, true);
			const float T = static_cast<float>(FMath::Max(0.0, Now() - Dayi.Since));
			WalkTime[1] += DeltaSeconds;
			switch (Dayi.Move)
			{
			case ERYRingMove::PunchLeft:
			case ERYRingMove::PunchRight:
			{
				// The clip hits after PunchDelay; before that he stands drawn back, so that he can be seen coming
				UAnimSequence* Clip = ClipOf(Dayi.Move == ERYRingMove::PunchLeft ? TEXT("Box_PunchL") : TEXT("Box_PunchR"));
				const float Hits = Rules().PunchDelay, Windup = Rules().DayiWindup;
				PlayClip(1, Clip, T < Windup - Hits * 0.6f ? Hits * 0.4f * FMath::Min(1.f, T / 0.2f) : Hits + T - Windup, false, 0.1f);
				break;
			}
			case ERYRingMove::Guard:   PlayClip(1, ClipOf(TEXT("Box_Block")), T, true, 0.08f); break;
			case ERYRingMove::Hit:     PlayClip(1, ClipOf(TEXT("HitReact")), T, false, 0.06f); break;
			case ERYRingMove::Down:
			case ERYRingMove::Over:    PlayClip(1, ClipOf(TEXT("Tased_Fall")), T, false, 0.08f); break;
			case ERYRingMove::Lying:   PlayClip(1, ClipOf(TEXT("Tased_Loop")), T, true, 0.2f); break;
			case ERYRingMove::GetUp:   PlayClip(1, ClipOf(TEXT("Tased_GetUp")), T, false, 0.15f); break;
			default:
				PlayClip(1, Match.Phase == ERYRingPhase::Win && Match.Loser == 0 ? ClipOf(FMath::Fmod(Clock, 0.92) < 0.46 ? TEXT("Box_PunchL") : TEXT("Box_PunchR")) : Speed > 25.f ? ClipOf(TEXT("Box_Stance")) : ClipOf(TEXT("Box_Guard")), WalkTime[1], true, 0.18f);
				break;
			}
			ShownMove = Dayi.Move;
		}
		else
		{
			const EPlace To = bAfter ? (bDancerActs ? EPlace::Curtain : EPlace::Centre) : Match.bDayi ? EPlace::Corner : EPlace::Gong;
			if (W.To != To)
			{
				Route(W, To);
				WalkTime[1] = 0.f;
			}
			// In time for the gong, and off the stage before the show goes on
			double Left = 0.0;
			FVector Last = W.At;
			for (const FVector& Point : W.Way) { Left += FVector::Dist(Last, Point); Last = Point; }
			const double Seconds = Match.Phase == ERYRingPhase::Ready ? Rules().ReadySeconds - 0.6 - Age : bAfter ? Rules().WinSeconds - 0.1 - Age : 2.0;
			const float Speed = static_cast<float>(FMath::Clamp(Left / FMath::Max(0.3, Seconds), RingLocal::RefereeSpeed, 420.0));
			const bool bWalks = Walk(W, Speed, DeltaSeconds);
			WalkTime[1] += DeltaSeconds * (bWalks ? Speed / FMath::Max(20.f, static_cast<float>(Stage->WalkSpeed.Y)) : 1.f);
			if (!bWalks)
			{
				const FVector ToGong = GetActorTransform().InverseTransformPosition(GongMesh->GetComponentLocation()) - W.At;
				const float Wanted = W.To == EPlace::Gong ? static_cast<float>((Clock - GongAt < 0.7 ? ToGong : Podium() - W.At).Rotation().Yaw) : W.To == EPlace::Corner ? RingLocal::RedYaw : Stage->Fit->StageYaw;
				W.Yaw = FMath::FixedTurn(W.Yaw, Wanted, 520.f * DeltaSeconds);
			}
			ShownDayi = W.At;
			ShownDayiYaw = W.Yaw;
			ShowBody(1, W.At, W.Yaw, bWalks || W.To != EPlace::Curtain);
			const float SinceGong = static_cast<float>(Clock - GongAt);
			if (bWalks)
			{
				PlayClip(1, Stage->WalkClips[1], WalkTime[1], true, 0.25f);
			}
			else if (W.To == EPlace::Gong && SinceGong < 0.45f)
			{
				PlayClip(1, ClipOf(TEXT("Box_PunchR")), Rules().PunchDelay + SinceGong, false, 0.05f);
			}
			else if (W.To == EPlace::Gong && Match.Phase == ERYRingPhase::Count)
			{
				PlayClip(1, ClipOf(TEXT("Box_Count")), Age, true, 0.2f);
			}
			else
			{
				PlayClip(1, ClipOf(W.To == EPlace::Corner ? TEXT("Box_Guard") : TEXT("Idle")), WalkTime[1], true, 0.25f);
			}
		}
		if (UCOMP_Avatar* Avatar = UCOMP_Avatar::Of(Stage->Bodies[1]))
		{
			Avatar->SetBodyMood(ERYAvatarMood::Smile, 0.5f);
		}
	}
}

// ---- gloves

void AClubRing::PlaceGlove(UStaticMeshComponent* Glove, const USkinnedMeshComponent* On, const USkeletalMeshComponent* Body, int32 Hand, bool bSee) const
{
	Glove->SetVisibility(bSee);
	if (!bSee)
	{
		return;
	}
	static const FName Bones[2][4] = { { TEXT("LeftHand"), TEXT("LeftHandMiddle1"), TEXT("LeftHandIndex1"), TEXT("LeftHandPinky1") }, { TEXT("RightHand"), TEXT("RightHandMiddle1"), TEXT("RightHandIndex1"), TEXT("RightHandPinky1") } };
	const USkinnedAsset* Asset = Body ? Body->GetSkinnedAsset() : nullptr;
	const int32 Middle = Asset ? Asset->GetRefSkeleton().FindBoneIndex(Bones[Hand][1]) : INDEX_NONE;
	if (Middle == INDEX_NONE)
	{
		Glove->SetVisibility(false);
		return;
	}
	const auto At = [On, Hand](int32 i) { return On->GetSocketLocation(Bones[Hand][i]); };
	const FVector Wrist = At(0), Knuckle = At(1);
	// The hands of the own view are drawn smaller and nearer: measured against the hand as the skeleton is drawn (its root is scaled)
	const FReferenceSkeleton& Skeleton = Asset->GetRefSkeleton();
	FVector Reach = Skeleton.GetRefBonePose()[Middle].GetTranslation();
	for (int32 Bone = Skeleton.GetParentIndex(Middle); Bone != INDEX_NONE; Bone = Skeleton.GetParentIndex(Bone))
	{
		Reach *= Skeleton.GetRefBonePose()[Bone].GetScale3D();
	}
	const double Real = FMath::Max(0.5, Reach.Size());
	Glove->SetWorldTransform(RingLocal::GloveFrame(Wrist, Knuckle, At(2), At(3), Hand, FVector::Dist(Wrist, Knuckle) / Real));
}

void AClubRing::HoldOwnGuard(ACH_Prisoner* Prisoner, int32 Side) const
{
	const double Clock = GetWorld()->GetTimeSeconds();
	const float T = static_cast<float>(Clock - PunchAt[Side]);
	const float Guard = bLocalGuard ? 1.f : 0.f;
	const float Bob = FMath::Sin(static_cast<float>(FMath::Fmod(Clock, 100.0)) * 5.5f);
	for (int32 Hand = 0; Hand < 2; ++Hand)
	{
		const double Out = Hand == FRYHandRig::Left ? -1.0 : 1.0;
		const bool bPunches = T < 0.34f && bPunchLeft[Side] == (Hand == FRYHandRig::Left);
		const float Far = bPunches ? FMath::SmoothStep(0.f, 0.11f, T) * (1.f - FMath::SmoothStep(0.15f, 0.34f, T)) : 0.f;
		FVector At = FMath::Lerp(FVector(38.0, 19.0 * Out, -20.0 + 0.7 * Bob * Out), FVector(31.0, 10.0 * Out, -7.0), static_cast<double>(Guard));
		At = FMath::Lerp(At, FVector(72.0, 3.0 * Out, -6.0), static_cast<double>(Far));
		// The thumb's side up in the guard, turned in as the fist flies; the palm looks at the other one
		const FVector Thumb = FMath::Lerp(FVector(-0.45, -0.15 * Out, 1.0), FVector(0.0, -1.0 * Out, 0.35), static_cast<double>(Far));
		const FVector Palm = FMath::Lerp(FVector(-0.35, -1.0 * Out, 0.0), FVector(-0.1, -0.35 * Out, -1.0), static_cast<double>(Far));
		Prisoner->GetFirstPersonHands()->HoldSmall(Hand, ERYHandPose::Grip, FTransform(FRotationMatrix::MakeFromZX(Thumb, Palm).ToQuat(), At));
	}
}

void AClubRing::UpdateGloves(float DeltaSeconds)
{
	for (int32 Side = 0; Side < 2; ++Side)
	{
		ACH_Prisoner* Who = Match.Phase == ERYRingPhase::Idle ? nullptr : SideOf(Side).Who.Get();
		const bool bDayiHas = Side == 1 && Match.bDayi && IsRunning();
		const USkeletalMeshComponent* Body = IsValid(Who) ? Who->GetMesh() : bDayiHas ? Stage->Bodies[1].Get() : nullptr;
		const bool bOwnView = IsValid(Who) && Who->IsLocallyControlled() && !Who->IsThirdPerson();
		const USkinnedMeshComponent* On = Body;
		if (bOwnView)
		{
			On = Who->GetFirstPersonHands();
			if (On && !Who->IsTased())
			{
				HoldOwnGuard(Who, Side);
			}
		}
		for (int32 Hand = 0; Hand < 2; ++Hand)
		{
			PlaceGlove(Gloves[Side * 2 + Hand], On, Body, Hand, On && On->IsVisible() && (bOwnView || Body->IsVisible()));
			Gloves[Side * 2 + Hand]->SetCastShadow(!bOwnView);
		}
	}
}

void AClubRing::UpdateFighterClips()
{
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const ACH_Prisoner* Who = Match.Phase == ERYRingPhase::Idle ? nullptr : SideOf(Side).Who.Get();
		UAnimInstance* Anim = IsValid(Who) && Who->GetMesh() ? Who->GetMesh()->GetAnimInstance() : nullptr;
		FName Wanted;
		if (Anim && !Who->IsTased() && !Who->IsGettingUp() && GetWorld()->GetTimeSeconds() - PunchAt[Side] > 0.42)
		{
			Wanted = Match.Phase == ERYRingPhase::Win ? (Match.Loser == Side ? NAME_None : FName(FMath::Fmod(GetWorld()->GetTimeSeconds(), 0.92) < 0.46 ? TEXT("Box_PunchL") : TEXT("Box_PunchR"))) : SideOf(Side).bGuard ? FName(TEXT("Box_Block")) : FName(TEXT("Box_Guard"));
		}
		UAnimMontage* Loop = Loops[Side].Get();
		const bool bPlays = Loop && Anim && Anim->Montage_IsPlaying(Loop);
		if (Wanted == LoopNames[Side] && (Wanted.IsNone() || bPlays))
		{
			continue;
		}
		if (bPlays && Wanted.IsNone())
		{
			Anim->Montage_Stop(0.2f, Loop);
		}
		Loops[Side] = nullptr;
		LoopNames[Side] = Wanted;
		if (UAnimSequence* Clip = Wanted.IsNone() ? nullptr : ClipOf(Wanted); Clip && Anim)
		{
			Loops[Side] = Anim->PlaySlotAnimationAsDynamicMontage(Clip, TEXT("UpperBody"), 0.12f, 0.15f, 1.f, 100000);
		}
	}
}

void AClubRing::UpdateStars()
{
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const FVector Eye = Camera ? Camera->GetCameraLocation() : FVector::ZeroVector;
	const float Clock = static_cast<float>(FMath::Fmod(GetWorld()->GetTimeSeconds(), 1000.0));
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FRYRingSide& S = SideOf(Side);
		const ACH_Prisoner* Who = S.Who;
		const bool bDown = Match.Loser == Side && (Match.Phase == ERYRingPhase::Count || Match.Phase == ERYRingPhase::RoundEnd);
		const bool bThere = IsRunning() && Match.Phase != ERYRingPhase::Win && (IsValid(Who) || (Side == 1 && Match.bDayi));
		const int32 Num = !bThere ? 0 : bDown ? 4 : FMath::Clamp((static_cast<int32>(S.Dizzy) - 5) / 20, 0, 4);
		const bool bOwnView = IsValid(Who) && Who->IsLocallyControlled() && !Who->IsThirdPerson();
		const USkeletalMeshComponent* Body = IsValid(Who) ? Who->GetMesh() : Stage->Bodies[1].Get();
		for (int32 i = 0; i < 4; ++i)
		{
			UStaticMeshComponent* Star = Stars[Side * 4 + i];
			Star->SetVisibility(i < Num);
			if (i >= Num)
			{
				continue;
			}
			const float Round = Clock * 3.4f + UE_TWO_PI * i / Num;
			FVector At;
			float Size = 1.f;
			if (bOwnView && Camera)
			{
				// Along the upper edge of his own view
				const FRotationMatrix View(Camera->GetCameraRotation());
				At = Eye + View.GetScaledAxis(EAxis::X) * (34.0 + 7.0 * FMath::Sin(Round)) + View.GetScaledAxis(EAxis::Y) * (19.0 * FMath::Cos(Round)) + View.GetScaledAxis(EAxis::Z) * (15.5 + 1.5 * FMath::Sin(Round));
				Size = 0.32f;
			}
			else
			{
				At = Body->GetSocketLocation(TEXT("Head")) + FVector(19.0 * FMath::Cos(Round), 19.0 * FMath::Sin(Round), 27.0 + 2.5 * FMath::Sin(Round * 2.f));
			}
			Star->SetWorldTransform(FTransform(FRotationMatrix::MakeFromXZ(Eye - At, FVector::UpVector).ToQuat() * FRotator(0.f, 0.f, 25.f * FMath::Sin(Round)).Quaternion(), At, FVector(Size)));
		}
	}
}

FTransform AClubRing::BowlBill(int32 Bill) const
{
	FRandomStream R(Bill * 6151 + 29);
	const float Round = R.FRandRange(0.f, UE_TWO_PI), Far = 11.f * FMath::Sqrt(R.FRand());
	const float Up = 97.f + FMath::Min(Bill, 40) * 0.28f + R.FRandRange(0.f, 1.5f);
	return FTransform(FRotator(R.FRandRange(-28.f, 28.f), R.FRandRange(0.f, 360.f), R.FRandRange(-28.f, 28.f)), FVector(Far * FMath::Cos(Round), Far * FMath::Sin(Round), Up)) * StandRoot->GetRelativeTransform();
}

void AClubRing::Multicast_Fx_Implementation(ERYRingFx Fx, uint8 Side, FVector_NetQuantize At)
{
	if (!URYTactileFX::ShowsCosmetics(this) || !bAboard || Side > 1)
	{
		return;
	}
	ACH_Prisoner* Who = SideOf(Side).Who;
	const bool bMine = IsValid(Who) && Who->IsLocallyControlled();
	static const FName Punches[] = { TEXT("SFX_Gym_Punch_01"), TEXT("SFX_Gym_Punch_02"), TEXT("SFX_Gym_Punch_03") };
	const auto Shake = [Who, bMine](float Scale)
	{
		if (const APlayerController* PC = bMine ? Cast<APlayerController>(Who->GetController()) : nullptr; PC && PC->PlayerCameraManager)
		{
			PC->PlayerCameraManager->StartCameraShake(URYImpactCameraShake::StaticClass(), Scale);
		}
	};
	switch (Fx)
	{
	case ERYRingFx::PunchLeft:
	case ERYRingFx::PunchRight:
	{
		const bool bLeft = Fx == ERYRingFx::PunchLeft;
		if (!bMine)
		{
			PunchAt[Side] = GetWorld()->GetTimeSeconds();
			bPunchLeft[Side] = bLeft;
			PlaySound(TEXT("SFX_Gym_Whoosh"), At, 0.3f, FMath::FRandRange(1.05f, 1.25f));
		}
		if (IsValid(Who))
		{
			Who->PlayOneShot(ClipOf(bLeft ? TEXT("Box_PunchL") : TEXT("Box_PunchR")));
			LoopNames[Side] = NAME_None; // the guard comes back after it
		}
		break;
	}
	case ERYRingFx::Hit:
	case ERYRingFx::Block:
	{
		const bool bHit = Fx == ERYRingFx::Hit;
		PlaySound(Punches[FMath::RandHelper(3)], At, bHit ? 1.f : 0.55f, FMath::FRandRange(0.92f, 1.08f) * (bHit ? 1.f : 0.8f));
		Shake(bHit ? 0.45f : 0.18f);
		if (bHit && IsValid(Who))
		{
			Who->PlayOneShot(ClipOf(TEXT("HitReact")), 1.4f);
			LoopNames[Side] = NAME_None;
			PunchAt[Side] = FMath::Max(PunchAt[Side], GetWorld()->GetTimeSeconds() - (bMine ? 1.0 : 0.15));
		}
		const FVector From = GetActorTransform().InverseTransformPosition(At) - Podium();
		for (int32 i = 0; i < 6; ++i)
		{
			if ((From | RingLocal::Dir(RingLocal::SideYaw(i))) > 80.0)
			{
				RopeKick[i] = 6.f; // he is at them
			}
		}
		break;
	}
	case ERYRingFx::Fall:
		PlaySound(TEXT("SFX_Gym_Thud_01"), At);
		Stage->PlayAt(Stage->CheerSound, At, 0.7f);
		Shake(0.8f);
		break;
	case ERYRingFx::Over:
		PlaySound(TEXT("SFX_Gym_Thud_01"), At);
		Shake(0.8f);
		if (Match.OpenRope < 6)
		{
			RopeKick[Match.OpenRope] = 14.f;
		}
		break;
	}
}
