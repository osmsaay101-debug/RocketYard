#include "Activities/ClubStage.h"
#include "Activities/ClubGlass.h"
#include "Activities/ClubRing.h"
#include "Activities/DormCanteen.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "Animation/ABP_ClubPerformer.h"
#include "Animation/AnimSequence.h"
#include "Animation/RYRagdoll.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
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
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_Smoking.h"
#include "Player/COMP_Stamina.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandRig.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"

namespace ClubLocal
{
	/** Every stage of every world in this process: one per match */
	TArray<TWeakObjectPtr<AClubStage>> All;

	const FName HandBone(TEXT("RightHand"));
	/** The eyes from the seat point, as the sitting clips have the head */
	const FVector SofaEye(10.0, 0.0, 135.0);
	const FVector StoolEye(37.0, 0.0, 168.0);
	/** Half the size of the box a seat is looked at by; its middle is on the floor */
	const FVector SofaBox(38.0, 32.0, 80.0);
	const FVector StoolBox(24.0, 24.0, 90.0);
	const FVector DrinkBox(8.0, 8.0, 14.0);
	/** The glasses where the fist closes round them (cm) */
	constexpr float GlassRadius = 3.4f;
	/** Somebody a floor above or below does not reach a seat (cm) */
	constexpr double SameFloor = 90.0;
	/** The dance floor and the podium's steps are floor, a table is not (cm) */
	constexpr double StepHeight = 36.0;
	/** The way of a thrown note */
	constexpr float FlightSeconds = 0.95f;
	constexpr float FlightGap = 0.09f;
	/** From the click to the notes leaving the fist */
	constexpr float LetGo = 0.24f;
	constexpr float ThrowSeconds = 0.6f;
	/** The least between two thank-yous, so that the dance goes on in a rain of money */
	constexpr float ThanksEvery = 5.f;
	/** The dance clips are made for 120 beats a minute; they are played slower or faster to fit the music (G-318) */
	constexpr float ClipBeat = 0.5f;
	/** One beat of his music (s): the dancer's has 100 beats a minute, dayı's 142.53 (Tools/Audio/make_club_music_g318.py) */
	constexpr float BeatOf(EClubPerformer Who) { return Who == EClubPerformer::Dancer ? 60.f / 100.f : 60.f / 142.53f; }

	template <typename T>
	T* Load(const TCHAR* Path)
	{
		return FPackageName::DoesPackageExist(FString(Path).Left(FString(Path).Find(TEXT("."), ESearchCase::CaseSensitive, ESearchDir::FromEnd))) ? LoadObject<T>(nullptr, Path) : nullptr;
	}

	void Tell(const APawn* Who, const FString& Text, ENotifySeverity Severity = ENotifySeverity::Info)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}

	bool IsDancer(EClubPerformer Who) { return Who == EClubPerformer::Dancer; }
	EClubPerformer OtherOne(EClubPerformer Who) { return IsDancer(Who) ? EClubPerformer::Dayi : EClubPerformer::Dancer; }
}

const FName AClubStage::BoatId(TEXT("Dancer"));

AClubStage::AClubStage()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(10.f);
	PrimaryActorTick.bCanEverTick = true;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	for (int32 i = 0; i < 2; ++i)
	{
		USkeletalMeshComponent* Body = CreateDefaultSubobject<USkeletalMeshComponent>(i == 0 ? TEXT("DancerBody") : TEXT("DayiBody"));
		Body->SetupAttachment(Root);
		Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Body->SetCanEverAffectNavigation(false);
		Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
		Body->SetVisibility(false);
		Bodies.Add(Body);
	}

	StageBlock = CreateDefaultSubobject<UCapsuleComponent>(TEXT("StageBlock"));
	StageBlock->SetupAttachment(Root);
	StageBlock->SetCapsuleSize(62.f, 95.f);
	StageBlock->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	StageBlock->SetCollisionResponseToAllChannels(ECR_Ignore);
	StageBlock->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	StageBlock->SetCanEverAffectNavigation(false);
	StageBlock->CanCharacterStepUpOn = ECB_No;

	auto MakeBox = [this](const FName Name)
	{
		UBoxComponent* Box = CreateDefaultSubobject<UBoxComponent>(Name);
		Box->SetupAttachment(Root);
		Box->SetCollisionEnabled(ECollisionEnabled::NoCollision); // until the ship has a place for it
		Box->SetCollisionResponseToAllChannels(ECR_Ignore);
		Box->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		Box->SetGenerateOverlapEvents(false);
		Box->SetCanEverAffectNavigation(false);
		return Box;
	};
	for (int32 i = 0; i < MaxSeats; ++i)
	{
		SeatBoxes.Add(MakeBox(*FString::Printf(TEXT("Seat_%02d"), i)));
	}
	auto MakeMesh = [this](const FName Name, USceneComponent* Parent)
	{
		UStaticMeshComponent* Mesh = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Mesh->SetupAttachment(Parent);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCanEverAffectNavigation(false);
		Mesh->SetCastShadow(false);
		Mesh->SetCullDistance(2500.f);
		return Mesh;
	};
	for (int32 i = 0; i < MaxDrinks; ++i)
	{
		DrinkBoxes.Add(MakeBox(*FString::Printf(TEXT("DrinkBox_%d"), i)));
		DrinkMeshes.Add(MakeMesh(*FString::Printf(TEXT("Drink_%d"), i), Root));
		DrinkLiquids.Add(MakeMesh(*FString::Printf(TEXT("DrinkLiquid_%d"), i), DrinkMeshes[i]));
	}

	Bills = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Bills"));
	Bills->SetupAttachment(Root);
	Bills->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Bills->SetCanEverAffectNavigation(false);
	Bills->SetCastShadow(false);
	Bills->SetCullDistances(0, 3000);

	for (int32 i = 0; i < MaxStageLights; ++i)
	{
		USpotLightComponent* L = CreateDefaultSubobject<USpotLightComponent>(*FString::Printf(TEXT("StageLight_%d"), i));
		L->SetupAttachment(Root);
		L->SetIntensityUnits(ELightUnits::Lumens);
		L->SetIntensity(0.f);
		L->SetAttenuationRadius(650.f);
		L->SetInnerConeAngle(16.f);
		L->SetOuterConeAngle(27.f);
		L->SetCastShadows(false);
		L->SetVisibility(false);
		L->MaxDrawDistance = 4500.f;
		L->MaxDistanceFadeRange = 800.f;
		StageLights.Add(L);
	}

	Music = CreateDefaultSubobject<UAudioComponent>(TEXT("Music"));
	Music->SetupAttachment(Root);
	Music->bAutoActivate = false;
	Music->bIsUISound = false;

	// Not plain FObjectFinders: a picture or a sound that is not there yet leaves a gap, not an error at every start
	DrinksTable = ClubLocal::Load<UDataTable>(TEXT("/Game/Data/DT_ClubDrinks.DT_ClubDrinks"));
#define CLUB_CLIP(Name) ClubLocal::Load<UAnimSequence>(TEXT("/Game/Art/Characters/G50/Anim_Club_" Name ".Anim_Club_" Name))
	BodyMeshes = { ClubLocal::Load<USkeletalMesh>(TEXT("/Game/Art/Characters/G50/SK_Club_Dancer.SK_Club_Dancer")), ClubLocal::Load<USkeletalMesh>(TEXT("/Game/Art/Characters/Avatar/SK_Av_Body.SK_Av_Body")) }; // G-274: he is dressed in BeginPlay
	DanceClips = { CLUB_CLIP("Dancer_Dance"), CLUB_CLIP("Dayi_Dance") };
	WalkClips = { CLUB_CLIP("Dancer_Walk"), CLUB_CLIP("Dayi_Walk") };
	LeaveClips = { CLUB_CLIP("Dancer_Huff"), CLUB_CLIP("Dayi_Bow") };
	ThanksClips = { CLUB_CLIP("Dancer_Thanks"), CLUB_CLIP("Dayi_Thanks") };
	BoredClip = CLUB_CLIP("Dancer_Bored");
#undef CLUB_CLIP
#define CLUB_BODY_CLIP(Name) ClubLocal::Load<UAnimSequence>(TEXT("/Game/Art/Characters/Rigged/" Name "." Name))
	DrinkClip = CLUB_BODY_CLIP("Anim_Prisoner_V3_Drink");
	TossClip = CLUB_BODY_CLIP("Anim_Prisoner_V3_TossMoney");
#undef CLUB_BODY_CLIP
#define CLUB_SOUND(Name) ClubLocal::Load<USoundBase>(TEXT("/Game/Audio/Club/" Name "." Name))
	MusicLoops = { CLUB_SOUND("MUS_Club_Dancer_Loop"), CLUB_SOUND("MUS_Club_Dayi_Loop") };
	FlickSounds = { CLUB_SOUND("SFX_Club_MoneyFlick_01"), CLUB_SOUND("SFX_Club_MoneyFlick_02"), CLUB_SOUND("SFX_Club_MoneyFlick_03") };
	GulpSounds = { CLUB_SOUND("SFX_Club_Gulp_01"), CLUB_SOUND("SFX_Club_Gulp_02") };
	BurpSounds = { CLUB_SOUND("SFX_Club_Burp_01"), CLUB_SOUND("SFX_Club_Burp_02") };
	ScratchSound = CLUB_SOUND("SFX_Club_RecordScratch");
	DrumRollSound = CLUB_SOUND("SFX_Club_DrumRoll");
	CheerSound = CLUB_SOUND("SFX_Club_Cheer");
	BooSound = CLUB_SOUND("SFX_Club_Boo");
	JingleSound = CLUB_SOUND("SFX_Club_CoinJingle");
	FizzSound = CLUB_SOUND("SFX_Club_SodaOpen");
	PourSound = CLUB_SOUND("SFX_Club_Pour");
	GlassDownSound = CLUB_SOUND("SFX_Club_GlassDown");
#undef CLUB_SOUND
	CloseSounds = ClubLocal::Load<USoundAttenuation>(TEXT("/Game/Audio/Club/ATT_Club_Close.ATT_Club_Close"));
	Music->AttenuationSettings = ClubLocal::Load<USoundAttenuation>(TEXT("/Game/Audio/Club/ATT_Club_Music.ATT_Club_Music"));
	if (UStaticMesh* Note = ClubLocal::Load<UStaticMesh>(TEXT("/Game/Art/Ships/Club/SM_Club_Bill.SM_Club_Bill")))
	{
		Bills->SetStaticMesh(Note);
	}
	for (int32 i = 0; i < 2; ++i)
	{
		Bodies[i]->SetSkeletalMesh(BodyMeshes[i]);
		Bodies[i]->SetAnimInstanceClass(UABP_ClubPerformer::StaticClass());
	}
}

void AClubStage::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AClubStage, Boat);
	DOREPLIFETIME(AClubStage, Act);
	DOREPLIFETIME(AClubStage, BillsThrown);
	DOREPLIFETIME(AClubStage, PaidForReturn);
	DOREPLIFETIME(AClubStage, Drinks);
}

AClubStage* AClubStage::SpawnFor(APirateBoatBase* InBoat)
{
	UWorld* World = InBoat ? InBoat->GetWorld() : nullptr;
	if (!World || !InBoat->HasAuthority())
	{
		return nullptr;
	}
	if (AClubStage* There = Get(World))
	{
		return There;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AClubStage* Stage = World->SpawnActor<AClubStage>(AClubStage::StaticClass(), InBoat->GetActorTransform(), Params);
	if (Stage)
	{
		Stage->Boat = InBoat;
		Stage->GoAboard();
		Stage->ForceNetUpdate();
		AClubRing::SpawnFor(Stage); // G-363
	}
	return Stage;
}

void AClubStage::BeginPlay()
{
	Super::BeginPlay();
	ClubLocal::All.AddUnique(this);
	if (Bills->GetStaticMesh() && URYTactileFX::ShowsCosmetics(this))
	{
		for (int32 i = 0; i < MostBills; ++i)
		{
			Bills->AddInstance(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector));
		}
	}
	if (URYTactileFX::ShowsCosmetics(this))
	{
		// G-274: the uncle wears the parts all others are made of. Here and not when he comes out: nothing is loaded in the middle of the show
		UCOMP_Avatar::Dress(Bodies[static_cast<int32>(EClubPerformer::Dayi)], DayiLook, true);
	}
	GoAboard();
}

void AClubStage::EndPlay(const EEndPlayReason::Type Reason)
{
	ClubLocal::All.RemoveAll([this](const TWeakObjectPtr<AClubStage>& S) { return !S.IsValid() || S.Get() == this; });
	Super::EndPlay(Reason);
}

AClubStage* AClubStage::Get(const UObject* WorldContext)
{
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	for (const TWeakObjectPtr<AClubStage>& S : ClubLocal::All)
	{
		if (S.IsValid() && S->GetWorld() == World)
		{
			return S.Get();
		}
	}
	return nullptr;
}

AClubStage* AClubStage::SatOn(const ACH_Prisoner* Prisoner)
{
	const USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	return Seat ? Cast<AClubStage>(Seat->GetOwner()) : nullptr;
}

const FClubDrink* AClubStage::DrinkOf(const ACH_Prisoner* Prisoner)
{
	const AClubStage* Stage = Prisoner ? Get(Prisoner) : nullptr;
	return Stage ? Stage->Drinks.FindByPredicate([Prisoner](const FClubDrink& D) { return D.Who == Prisoner; }) : nullptr;
}

double AClubStage::ServerNow() const
{
	const AGameStateBase* GS = GetWorld()->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
}

// =====================================================================================================================
// The ship
// =====================================================================================================================

bool AClubStage::GoAboard()
{
	if (Fit)
	{
		return true;
	}
	UCOMP_BoatVoyage* Voyage = IsValid(Boat) ? Boat->Voyage.Get() : nullptr;
	if (!Voyage || Voyage->GetNumBoatActors() == 0 || !Voyage->ShipFitsTable)
	{
		return false; // a client: the boat has not said yet which one it is
	}
	const FRYShipFitRow* Row = Voyage->ShipFitsTable->FindRow<FRYShipFitRow>(TEXT("Club"), TEXT("ClubStage"), false);
	if (!Row || Row->StagePath.Num() < 2)
	{
		return false;
	}
	Fit = Row;
	Podium = Fit->StagePath[0];
	WayLength = 0.f;
	for (int32 i = 1; i < Fit->StagePath.Num(); ++i)
	{
		WayLength += FVector::Dist(Fit->StagePath[i - 1], Fit->StagePath[i]);
	}
	ShownYaw = Fit->StageYaw;

	ensureMsgf(Fit->Seats.Num() <= MaxSeats, TEXT("The club ship has %d seats, only %d can be used"), Fit->Seats.Num(), MaxSeats);
	for (int32 i = 0; i < FMath::Min(Fit->Seats.Num(), MaxSeats); ++i)
	{
		const FRYShipSeat& Seat = Fit->Seats[i];
		SeatBoxes[i]->SetRelativeLocationAndRotation(Seat.At, FRotator(0.f, Seat.Yaw, 0.f));
		SeatBoxes[i]->SetBoxExtent(Seat.bBarStool ? ClubLocal::StoolBox : ClubLocal::SofaBox);
		SeatBoxes[i]->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	}
	for (int32 i = 0; i < FMath::Min3(Fit->DrinkKinds.Num(), Fit->DrinkPlaces.Num(), MaxDrinks); ++i)
	{
		const FRYClubDrinkRow* Drink = DrinkRow(i);
		if (!Drink)
		{
			continue;
		}
		const FVector4& At = Fit->DrinkPlaces[i];
		DrinkMeshes[i]->SetStaticMesh(Drink->Mesh);
		DrinkMeshes[i]->SetRelativeLocationAndRotation(FVector(At), FRotator(0.f, At.W, 0.f));
		DrinkLiquids[i]->SetStaticMesh(Drink->Liquid);
		DrinkLiquids[i]->SetRelativeLocation(FVector(0.0, 0.0, Drink->LiquidBottom));
		DrinkBoxes[i]->SetRelativeLocation(FVector(At) + FVector(0.0, 0.0, ClubLocal::DrinkBox.Z));
		DrinkBoxes[i]->SetBoxExtent(ClubLocal::DrinkBox);
		DrinkBoxes[i]->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	}
	StageBlock->SetRelativeLocation(Podium + FVector(0.0, 0.0, StageBlock->GetUnscaledCapsuleHalfHeight()));
	StageBlock->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Music->SetRelativeLocation(Podium + FVector(0.0, 0.0, 160.0));
	for (int32 i = 0; i < FMath::Min(Fit->StageLights.Num(), MaxStageLights); ++i)
	{
		StageLights[i]->SetRelativeLocationAndRotation(Fit->StageLights[i], (Podium + FVector(0.0, 0.0, 95.0) - Fit->StageLights[i]).Rotation());
	}
	// Its origin is the hull's: all the places above are in the hull's space
	Voyage->AddPassenger(this, FTransform::Identity);
	return true;
}

bool AClubStage::IsOpen() const
{
	return Fit && IsValid(Boat) && Boat->Voyage->IsDocked();
}

const FRYClubDrinkRow* AClubStage::DrinkRow(int32 Kind) const
{
	return Fit && DrinksTable && Fit->DrinkKinds.IsValidIndex(Kind) ? DrinksTable->FindRow<FRYClubDrinkRow>(Fit->DrinkKinds[Kind], TEXT("ClubDrinks"), false) : nullptr;
}

int32 AClubStage::SeatIndexOf(const UActorComponent* Component) const
{
	const int32 Index = Component ? SeatBoxes.IndexOfByPredicate([Component](const UBoxComponent* B) { return B == Component; }) : INDEX_NONE;
	return Fit && Fit->Seats.IsValidIndex(Index) ? Index : INDEX_NONE;
}

int32 AClubStage::DrinkIndexOf(const UActorComponent* Component) const
{
	return Component ? DrinkBoxes.IndexOfByPredicate([Component](const UBoxComponent* B) { return B == Component; }) : INDEX_NONE;
}

ACH_Prisoner* AClubStage::SeatedIn(int32 Seat) const
{
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (It->GetSeat() == SeatBoxes[Seat])
		{
			return *It;
		}
	}
	return nullptr;
}

FVector AClubStage::GetSeatEye(const ACH_Prisoner* Prisoner)
{
	return Prisoner->GetSeatPose() == ERYSeatPose::BarStool ? ClubLocal::StoolEye : ClubLocal::SofaEye;
}

// =====================================================================================================================
// The act: the same on every machine
// =====================================================================================================================

FVector AClubStage::AlongWay(float Way, FVector* OutDirection) const
{
	const TArray<FVector>& P = Fit->StagePath;
	for (int32 i = 1; i < P.Num(); ++i)
	{
		const float Part = FVector::Dist(P[i - 1], P[i]);
		if (Way <= Part || i == P.Num() - 1)
		{
			if (OutDirection)
			{
				*OutDirection = (P[i] - P[i - 1]).GetSafeNormal2D();
			}
			return FMath::Lerp(P[i - 1], P[i], FMath::Clamp(static_cast<double>(Way) / FMath::Max(1.f, Part), 0.0, 1.0));
		}
		Way -= Part;
	}
	return Podium;
}

FClubMoment AClubStage::MomentAt(double Age) const
{
	FClubMoment M;
	M.Who = Act.Who;
	float T = static_cast<float>(FMath::Max(0.0, Age));
	if (Act.bChange)
	{
		const EClubPerformer Gone = ClubLocal::OtherOne(Act.Who);
		const auto Of = [](const FVector2D& Pair, EClubPerformer Who) { return static_cast<float>(ClubLocal::IsDancer(Who) ? Pair.X : Pair.Y); };
		const float Out = WayLength / FMath::Max(20.f, Of(WalkSpeed, Gone)), In = WayLength / FMath::Max(20.f, Of(WalkSpeed, Act.Who));
		const float Parts[] = { Of(LeaveSeconds, Gone), Out, EmptySeconds, In };
		int32 Step = 0;
		while (Step < 4 && T >= Parts[Step])
		{
			T -= Parts[Step++];
		}
		M.Step = static_cast<FClubMoment::EStep>(Step);
		if (Step < 2)
		{
			M.Who = Gone;
		}
		M.Way = Step == 1 ? T * WayLength / Out : Step == 2 ? WayLength : Step == 3 ? WayLength - T * WayLength / In : 0.f;
	}
	M.Time = T;
	return M;
}

FClubMoment AClubStage::GetMoment() const
{
	return MomentAt(ServerNow() - Act.Since);
}

FVector AClubStage::GetPerformerLocation() const
{
	return Fit ? GetActorTransform().TransformPosition(AlongWay(GetMoment().Way)) : GetActorLocation();
}

void AClubStage::OnRep_Act()
{
}

void AClubStage::OnRep_Bills()
{
	BillsShown = -1; // UpdateBills puts them in place
}

// =====================================================================================================================
// Server
// =====================================================================================================================

void AClubStage::StartAct(EClubPerformer Who, bool bChange)
{
	if (bChange || Who != Act.Who || GetMoment().Step != FClubMoment::EStep::Dancing)
	{
		Act.Since = ServerNow(); // else she just goes on: the music does not start over as the ship moors
		Act.bChange = bChange;
	}
	Act.Who = Who;
	Act.bBored = false;
	Unpaid = 0.f;
	bWarned = false;
	PaidForReturn = 0;
	BillsThrown = 0; // who leaves takes the money along
	OnRep_Bills();
	ForceNetUpdate();
}

bool AClubStage::AnyoneAboard() const
{
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (!It->IsAdminSpectating() && Boat->Voyage->IsAboard(*It))
		{
			return true;
		}
	}
	return false;
}

void AClubStage::TellAboard(const FString& Text) const
{
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (Boat->Voyage->IsAboard(*It))
		{
			ClubLocal::Tell(*It, Text);
		}
	}
}

void AClubStage::ServerWatch(float Seconds)
{
	const bool bOpen = IsOpen();
	if (bOpen != bWasOpen)
	{
		// She dances as the ship comes in, whatever happened the night before; the glasses stay on board
		bWasOpen = bOpen;
		StartAct(EClubPerformer::Dancer, false);
		Drinks.Reset();
		NextUse.Reset();
		for (TActorIterator<AClubGlass> It(GetWorld()); It; ++It)
		{
			It->Destroy(); // G-103: those on the floor too
		}
	}
	const double Now = GetWorld()->GetTimeSeconds();
	for (int32 i = Drinks.Num() - 1; i >= 0; --i)
	{
		const ACH_Prisoner* Who = Drinks[i].Who;
		const bool bEmpty = Drinks[i].SipsLeft == 0 && Now >= NextUse.FindRef(Drinks[i].Who.Get());
		// Something else in his hands, knocked down, gone: the glass is gone too
		if (!IsValid(Who) || bEmpty || !CanUseClub(Who) || Who->GetEquippedToolSlot() != 0)
		{
			if (IsValid(Who))
			{
				Multicast_Fx(Drinks[i].Who, EClubFx::PutDown, Drinks[i].Kind, 0);
			}
			Drinks.RemoveAt(i);
			ForceNetUpdate();
		}
	}
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (SatOn(*It) == this && (It->IsTased() || !bOpen))
		{
			StandUp(*It); // the shock throws him out; nobody sails away on a sofa
		}
	}
	if (const AClubRing* Ring = AClubRing::Get(this); Ring && Ring->IsRunning())
	{
		return; // G-363: they watch the match, nobody sulks
	}
	if (!bOpen || !ClubLocal::IsDancer(Act.Who) || GetMoment().Step != FClubMoment::EStep::Dancing || !AnyoneAboard())
	{
		return;
	}
	Unpaid += Seconds;
	if (Unpaid >= PatienceSeconds)
	{
		TellAboard(TEXT("Para atan yok! Dansöz küstü, sahneye Dayı çıkıyor."));
		StartAct(EClubPerformer::Dayi, true);
		return;
	}
	if (!Act.bBored && Unpaid >= PatienceSeconds * BoredAfter)
	{
		Act.bBored = true;
		ForceNetUpdate();
		TellAboard(TEXT("Dansöz sıkıldı, para atan yok..."));
	}
}

bool AClubStage::CanUseClub(const ACH_Prisoner* Prisoner) const
{
	const URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	return IsValid(Prisoner) && !AClubRing::IsFighter(Prisoner) && !Prisoner->IsTased() && !Prisoner->IsGettingUp() && !Prisoner->IsHandsUp() && !Prisoner->IsAdminSpectating() && !Prisoner->GetCarriedActor()
		&& !Prisoner->GetHeldFloppingFish() && !(Tactile && Tactile->GetActiveStation()) && (!Prisoner->IsSeated() || SatOn(Prisoner) == this);
}

bool AClubStage::TakeTurn(ACH_Prisoner* Prisoner)
{
	const double Now = GetWorld()->GetTimeSeconds();
	double& Next = NextUse.FindOrAdd(Prisoner, 0.0);
	if (Now < Next)
	{
		return false;
	}
	Next = Now + UseCooldown;
	return true;
}

bool AClubStage::SeesStage(const ACH_Prisoner* Prisoner) const
{
	FVector Eye, End;
	Prisoner->GetInteractionTrace(Eye, End);
	const FVector Chest = GetPerformerLocation() + FVector(0.0, 0.0, 120.0);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ClubSight), false, Prisoner);
	Params.AddIgnoredActor(this);
	Params.AddIgnoredActor(Boat);
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		Params.AddIgnoredActor(*It); // over the heads of those in front
	}
	return FVector::Dist(Eye, Chest) <= TossRange && !GetWorld()->LineTraceTestByChannel(Eye, Chest, ECC_Visibility, Params);
}

void AClubStage::ServerToss(ACH_Prisoner* Prisoner)
{
	// Who: the caller's own body, aboard, his hands free (or on a seat of this ship). How far: TossRange with a free line of sight,
	// from the eyes the server has for him; the client sends no aim and no amount. How often: UseCooldown.
	if (!HasAuthority() || !IsOpen() || !CanUseClub(Prisoner) || !TakeTurn(Prisoner) || !Boat->Voyage->IsAboard(Prisoner)
		|| GetMoment().Step != FClubMoment::EStep::Dancing || !SeesStage(Prisoner))
	{
		return;
	}
	if (!Prisoner->GetStashComponent()->SpendPersonalCoins(TossCost))
	{
		ClubLocal::Tell(Prisoner, FString::Printf(TEXT("Atacak paran yok, %d lazım."), TossCost), ENotifySeverity::Warning);
		return;
	}
	const int32 First = BillsThrown;
	BillsThrown += BillsPerToss;
	Unpaid = 0.f;
	Act.bBored = false;
	bWarned = false;
	Multicast_Fx(Prisoner, EClubFx::Toss, 0, First);
	OnRep_Bills();
	if (AClubRing* Ring = AClubRing::Get(this); Ring && Ring->IsRunning())
	{
		Ring->AddToPot(TossCost); // G-363: for the winner
	}
	else if (!ClubLocal::IsDancer(Act.Who))
	{
		PaidForReturn += TossCost;
		if (PaidForReturn >= ReturnCost)
		{
			TellAboard(TEXT("Dayı parasını aldı, dansöz geri dönüyor!"));
			StartAct(EClubPerformer::Dancer, true);
		}
	}
	ForceNetUpdate();
}

void AClubStage::ServerBuy(ACH_Prisoner* Prisoner, int32 Kind)
{
	// Who: the caller's own body, his hands free. How far: ReachRange from the eyes the server has for him to that glass on the
	// counter; the client only says which. How often: UseCooldown.
	const FRYClubDrinkRow* Drink = DrinkRow(Kind);
	if (!HasAuthority() || !IsOpen() || !Drink || !CanUseClub(Prisoner) || !TakeTurn(Prisoner) || Kind >= Fit->DrinkPlaces.Num())
	{
		return;
	}
	FVector Eye, End;
	Prisoner->GetInteractionTrace(Eye, End);
	if (FVector::Dist(Eye, GetActorTransform().TransformPosition(FVector(Fit->DrinkPlaces[Kind]))) > ReachRange + 40.f)
	{
		return;
	}
	if (DrinkOf(Prisoner) || ADormCanteen::TreatOf(Prisoner) || UCOMP_Smoking::Smokes(Prisoner))
	{
		ClubLocal::Tell(Prisoner, TEXT("Önce elindekini bitir."));
		return;
	}
	if (Drink->Price > 0 && !Prisoner->GetStashComponent()->SpendPersonalCoins(Drink->Price))
	{
		ClubLocal::Tell(Prisoner, FString::Printf(TEXT("Paran yetmiyor, %d lazım."), Drink->Price), ENotifySeverity::Warning);
		return;
	}
	if (Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	FClubDrink& New = Drinks.AddDefaulted_GetRef();
	New.Who = Prisoner;
	New.Kind = static_cast<uint8>(Kind);
	New.SipsLeft = static_cast<uint8>(FMath::Clamp(Drink->Sips, 1, 20));
	Multicast_Fx(Prisoner, EClubFx::Buy, New.Kind, 0);
	ForceNetUpdate();
}

void AClubStage::ServerSip(ACH_Prisoner* Prisoner)
{
	// Who: only the drink in his own hand. How far: it is in his hand. How often: one sip per SipSeconds.
	FClubDrink* Mine = Drinks.FindByPredicate([Prisoner](const FClubDrink& D) { return D.Who == Prisoner; });
	const FRYClubDrinkRow* Drink = Mine ? DrinkRow(Mine->Kind) : nullptr;
	if (!HasAuthority() || !Drink || Mine->SipsLeft == 0 || !CanUseClub(Prisoner) || !TakeTurn(Prisoner))
	{
		return;
	}
	NextUse.FindOrAdd(Prisoner) = GetWorld()->GetTimeSeconds() + SipSeconds * 0.9;
	--Mine->SipsLeft;
	Prisoner->GetStaminaComponent()->AddStamina(Drink->EnergyPerSip);
	Multicast_Fx(Prisoner, FMath::FRand() < Drink->BurpChance ? EClubFx::Burp : EClubFx::Sip, Mine->Kind, 0);
	ForceNetUpdate();
}

void AClubStage::ServerPutDown(ACH_Prisoner* Prisoner)
{
	// Who, how far: only the drink in his own hand. How often: it is gone then, a second call finds none.
	const int32 Mine = Drinks.IndexOfByPredicate([Prisoner](const FClubDrink& D) { return D.Who == Prisoner; });
	if (HasAuthority() && Mine != INDEX_NONE)
	{
		Multicast_Fx(Prisoner, EClubFx::PutDown, Drinks[Mine].Kind, 0);
		Drinks.RemoveAt(Mine);
		ForceNetUpdate();
	}
}

bool AClubStage::ServerDrop(ACH_Prisoner* Prisoner)
{
	// Who, how far, how often: UCOMP_PrisonerCarry::Server_DropHeld; only the glass in his own hand, onto the ground before him
	const int32 Mine = Drinks.IndexOfByPredicate([Prisoner](const FClubDrink& D) { return D.Who == Prisoner; });
	FVector Ground;
	if (!HasAuthority() || !Fit || Mine == INDEX_NONE || Drinks[Mine].SipsLeft == 0 || !UCOMP_PrisonerCarry::FindGroundBefore(*Prisoner, 55.f, nullptr, Ground))
	{
		return false;
	}
	// First out of his hand, then onto the floor: never both
	const FClubDrink Was = Drinks[Mine];
	Drinks.RemoveAt(Mine);
	const FTransform At(FRotator(0.f, Prisoner->GetActorRotation().Yaw, 0.f), Ground);
	AClubGlass* Glass = GetWorld()->SpawnActorDeferred<AClubGlass>(AClubGlass::StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Glass)
	{
		Drinks.Add(Was);
		return false;
	}
	Glass->Stage = this;
	Glass->Kind = Was.Kind;
	Glass->SipsLeft = Was.SipsLeft;
	Glass->FinishSpawning(At);
	if (Boat->Voyage->IsAboard(Prisoner))
	{
		Glass->AttachToActor(this, FAttachmentTransformRules::KeepWorldTransform); // rocks with the ship
	}
	Multicast_Fx(Prisoner, EClubFx::PutDown, Was.Kind, 0);
	ForceNetUpdate();
	return true;
}

void AClubStage::ServerTake(ACH_Prisoner* Prisoner, AClubGlass* Glass)
{
	// Who: the caller's own body, his hands free. How far: ReachRange from the eyes the server has for him to the glass. How often:
	// UseCooldown, and the glass is gone from the floor then.
	if (!HasAuthority() || !IsValid(Glass) || Glass->Stage != this || !CanUseClub(Prisoner) || !TakeTurn(Prisoner))
	{
		return;
	}
	FVector Eye, End;
	Prisoner->GetInteractionTrace(Eye, End);
	if (FVector::Dist(Eye, Glass->GetActorLocation()) > ReachRange + 40.f)
	{
		return;
	}
	if (DrinkOf(Prisoner) || ADormCanteen::TreatOf(Prisoner) || UCOMP_Smoking::Smokes(Prisoner))
	{
		ClubLocal::Tell(Prisoner, TEXT("Önce elindekini bitir."));
		return;
	}
	if (Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	FClubDrink New;
	New.Who = Prisoner;
	New.Kind = Glass->Kind;
	New.SipsLeft = Glass->SipsLeft;
	Glass->Destroy();
	Drinks.Add(New);
	ForceNetUpdate();
}

void AClubStage::SitDown(ACH_Prisoner* Prisoner, int32 Seat)
{
	if (!HasAuthority() || !IsOpen() || !Fit->Seats.IsValidIndex(Seat) || Seat >= MaxSeats || !CanUseClub(Prisoner) || Prisoner->IsSeated())
	{
		return;
	}
	const double Floor = SeatBoxes[Seat]->GetComponentLocation().Z;
	if (FMath::Abs(Prisoner->GetActorLocation().Z - Prisoner->GetSimpleCollisionHalfHeight() - Floor) > ClubLocal::SameFloor)
	{
		return; // a sofa of the deck above
	}
	if (const ACH_Prisoner* Other = SeatedIn(Seat); Other && Other != Prisoner)
	{
		ClubLocal::Tell(Prisoner, TEXT("Burası dolu."));
		return;
	}
	if (Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	Prisoner->SitInSeat(SeatBoxes[Seat], Fit->Seats[Seat].bBarStool ? ERYSeatPose::BarStool : ERYSeatPose::Sofa);
}

void AClubStage::StandUp(ACH_Prisoner* Prisoner)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || SatOn(Prisoner) != this)
	{
		return;
	}
	const FTransform Seat = Prisoner->GetSeat()->GetComponentTransform();
	const bool bStool = Prisoner->GetSeatPose() == ERYSeatPose::BarStool;
	Prisoner->LeaveSeat();
	if (RYRagdoll::IsActive(Prisoner))
	{
		return; // its own recovery puts the body back on its feet
	}

	// In front of the sofa; behind or beside the stool, whose front is the counter
	static const FVector2D SofaSpots[] = { { 72.f, 0.f }, { 66.f, 38.f }, { 66.f, -38.f }, { 92.f, 0.f }, { 84.f, 60.f }, { 84.f, -60.f }, { 120.f, 0.f }, { 0.f, 85.f }, { 0.f, -85.f }, { 45.f, 85.f }, { 45.f, -85.f }, { 110.f, 60.f }, { 110.f, -60.f }, { 150.f, 0.f }, { 172.f, 0.f }, { -80.f, 0.f } };
	static const FVector2D StoolSpots[] = { { -62.f, 0.f }, { -56.f, 36.f }, { -56.f, -36.f }, { 0.f, 66.f }, { 0.f, -66.f }, { -90.f, 0.f }, { -84.f, 55.f }, { -84.f, -55.f }, { 62.f, 0.f } };
	const TConstArrayView<FVector2D> Spots = bStool ? TConstArrayView<FVector2D>(StoolSpots) : TConstArrayView<FVector2D>(SofaSpots);
	const UCapsuleComponent* Capsule = Prisoner->GetCapsuleComponent();
	const float HalfHeight = Prisoner->GetDefaultHalfHeight();
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule ? Capsule->GetScaledCapsuleRadius() : 34.f, HalfHeight);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(ClubStandUp), false, Prisoner);
	const FRotator Face(0.f, Prisoner->GetController() ? Prisoner->GetControlRotation().Yaw : Seat.Rotator().Yaw, 0.f);
	auto PutAt = [&](const FVector& Loc)
	{
		if (!Prisoner->TeleportTo(Loc, Face, false, true))
		{
			return false;
		}
		if (UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
		Prisoner->ForceNetUpdate();
		return true;
	};
	for (const FVector2D& Spot : Spots)
	{
		const FVector At = Seat.TransformPositionNoScale(FVector(Spot.X, Spot.Y, HalfHeight));
		FHitResult Ground;
		if (!World->LineTraceSingleByChannel(Ground, At, At - FVector(0.f, 0.f, HalfHeight + 40.f), ECC_Pawn, Params) || Ground.bStartPenetrating || Ground.ImpactNormal.Z < 0.7f
			|| FMath::Abs(Ground.ImpactPoint.Z - Seat.GetLocation().Z) > ClubLocal::StepHeight)
		{
			continue; // not up onto the table
		}
		const FVector Loc = Ground.ImpactPoint + FVector(0.f, 0.f, HalfHeight + 3.f);
		FHitResult Wall;
		if (World->OverlapBlockingTestByChannel(Loc, FQuat::Identity, ECC_Pawn, Shape, Params)
			// never through a wall: the way there is open above the backrests
			|| World->LineTraceSingleByObjectType(Wall, Seat.TransformPositionNoScale(FVector(0.f, 0.f, 125.f)), FVector(Loc.X, Loc.Y, Seat.GetLocation().Z + 125.f), FCollisionObjectQueryParams(ECC_WorldStatic), Params))
		{
			continue;
		}
		if (PutAt(Loc))
		{
			return;
		}
	}
	PutAt(Seat.TransformPositionNoScale(FVector(0.f, 0.f, HalfHeight + (bStool ? 78.f : 48.f)))); // somebody stands in every spot: up onto the seat
}

void AClubStage::Interact_Implementation(AController* Interactor)
{
	// The use key of UCOMP_PrisonerInteraction: who and how often are checked there and in the functions below. How far: the server
	// looks along his view again, because it needs to know which seat or glass it is.
	ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (!HasAuthority() || !Prisoner)
	{
		return;
	}
	if (SatOn(Prisoner) == this)
	{
		StandUp(Prisoner);
		return;
	}
	FVector Eye, End;
	Prisoner->GetInteractionTrace(Eye, End);
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(ClubUse), false, Prisoner);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Eye, End, ECC_Visibility, Params))
	{
		return;
	}
	if (const int32 Seat = SeatIndexOf(Hit.GetComponent()); Seat != INDEX_NONE)
	{
		SitDown(Prisoner, Seat);
	}
	else if (const int32 Kind = DrinkIndexOf(Hit.GetComponent()); Kind != INDEX_NONE)
	{
		ServerBuy(Prisoner, Kind);
	}
}

ERYUse AClubStage::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return SeatIndexOf(Hit.GetComponent()) != INDEX_NONE ? ERYUse::Ride : ERYUse::Use;
}

ERYHandGesture AClubStage::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return DrinkIndexOf(Hit.GetComponent()) != INDEX_NONE ? ERYHandGesture::Grab : ERYHandGesture::None;
}

FText AClubStage::GetInteractPrompt_Implementation() const
{
	return FText::GetEmpty(); // HandsPrompt says it: it knows which seat or glass he looks at
}

// =====================================================================================================================
// The player's own machine
// =====================================================================================================================

AClubStage::FLook AClubStage::FindLook(const ACH_Prisoner* Prisoner) const
{
	FLook Look;
	FVector Eye, End;
	Prisoner->GetInteractionTrace(Eye, End);
	const FVector Aim = (End - Eye).GetSafeNormal();
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(ClubLook), false, Prisoner);
	if (GetWorld()->LineTraceSingleByChannel(Hit, Eye, End, ECC_Visibility, Params) && Hit.GetActor())
	{
		Look.At = Hit.ImpactPoint;
		if (Hit.GetActor() == this)
		{
			Look.Index = DrinkIndexOf(Hit.GetComponent());
			if (Look.Index != INDEX_NONE)
			{
				Look.What = ELook::Drink;
				return Look;
			}
			Look.Index = SeatIndexOf(Hit.GetComponent());
			if (Look.Index != INDEX_NONE && !Prisoner->IsSeated()
				&& FMath::Abs(Prisoner->GetActorLocation().Z - Prisoner->GetSimpleCollisionHalfHeight() - SeatBoxes[Look.Index]->GetComponentLocation().Z) <= ClubLocal::SameFloor)
			{
				Look.What = ELook::Seat;
				return Look;
			}
		}
		else if (Hit.GetActor()->Implements<UInteractableInterface>())
		{
			Look.What = ELook::Other;
			return Look;
		}
	}
	// Who dances: anywhere near the line of sight, from the feet to over the head
	const FVector Feet = GetPerformerLocation();
	FVector OnSight, OnBody;
	FMath::SegmentDistToSegmentSafe(Eye, Eye + Aim * TossRange, Feet, Feet + FVector(0.0, 0.0, 185.0), OnSight, OnBody);
	if (FVector::Dist(OnSight, OnBody) < 55.0 && GetMoment().Step == FClubMoment::EStep::Dancing && Boat->Voyage->IsAboard(Prisoner) && SeesStage(Prisoner))
	{
		Look.What = ELook::Performer;
		Look.At = OnBody;
	}
	return Look;
}

bool AClubStage::HandleUseKey(ACH_Prisoner* Prisoner)
{
	AClubStage* Stage = Get(Prisoner);
	if (!Stage || !Stage->IsOpen() || !Stage->CanUseClub(Prisoner))
	{
		return false;
	}
	UCOMP_PrisonerInteraction* Keys = Prisoner->GetInteractionComponent();
	URYFirstPersonHands* Hands = Prisoner->GetFirstPersonHands();
	const FLook Look = Stage->FindLook(Prisoner);
	switch (Look.What)
	{
	case ELook::Performer:
		if (Prisoner->GetStashComponent()->PersonalBlackMarketCoins >= Stage->TossCost && Stage->ThrowAge > Stage->UseCooldown)
		{
			Stage->Thrower = Prisoner;
			Stage->ThrowAge = 0.f;
			if ((Prisoner->GetEquippedToolSlot() != 0 || DrinkOf(Prisoner) || UCOMP_Smoking::Smokes(Prisoner)) && Hands)
			{
				Hands->PlayGesture(ERYHandGesture::Throw, Look.At); // the other hand
			}
		}
		Keys->Server_ClubToss();
		return true;
	case ELook::Drink:
		if (Hands)
		{
			Hands->PlayGesture(ERYHandGesture::Grab, Look.At);
		}
		Keys->Server_ClubBuy(static_cast<uint8>(Look.Index));
		return true;
	case ELook::None:
		if (DrinkOf(Prisoner))
		{
			Keys->Server_ClubSip(true);
			return true;
		}
		return false;
	default:
		return false;
	}
}

bool AClubStage::HandleClick(ACH_Prisoner* Prisoner)
{
	const FClubDrink* Mine = DrinkOf(Prisoner);
	AClubStage* Stage = Mine ? Get(Prisoner) : nullptr;
	if (!Stage)
	{
		return false;
	}
	FGlass* Glass = Stage->GlassOf(Prisoner);
	if (Mine->SipsLeft > 0 && Stage->CanUseClub(Prisoner) && Glass && Glass->SipAge >= Stage->SipSeconds)
	{
		Glass->SipAge = 0.f; // at once on his own screen
		Prisoner->GetInteractionComponent()->Server_ClubSip(false);
	}
	return true;
}

FText AClubStage::HandsPrompt(const ACH_Prisoner* Prisoner, float& OutProgress)
{
	const AClubStage* Stage = Get(Prisoner);
	if (!Stage || !Stage->Fit || !Stage->CanUseClub(Prisoner))
	{
		return FText::GetEmpty();
	}
	const FClubDrink* Mine = DrinkOf(Prisoner);
	const bool bSeated = SatOn(Prisoner) == Stage;
	if (!Mine && !bSeated && (!Stage->IsOpen() || !Stage->Boat->Voyage->IsAboard(Prisoner)))
	{
		return FText::GetEmpty();
	}
	const FString Use = RYUseKeys::Tag(ERYUse::Use), Ride = RYUseKeys::Tag(ERYUse::Ride);
	const FString More = Mine ? FString(TEXT("   -   [SOL TIK] İç")) : bSeated ? TEXT("   -   ") + Ride + TEXT(" Kalk") : FString();
	const int32 Coins = Prisoner->GetStashComponent()->PersonalBlackMarketCoins;
	const FLook Look = Stage->IsOpen() ? Stage->FindLook(Prisoner) : FLook();
	switch (Look.What)
	{
	case ELook::Performer:
	{
		if (Coins < Stage->TossCost)
		{
			return FText::FromString(FString::Printf(TEXT("Atacak paran yok ($%d lazım)"), Stage->TossCost) + More);
		}
		FString Line = FString::Printf(TEXT("%s Para At ($%d)"), *Use, Stage->TossCost);
		if (const AClubRing* Ring = AClubRing::Get(Stage); Ring && Ring->IsRunning())
		{
			Line += FString::Printf(TEXT("   -   Kasede $%d"), Ring->GetPot());
		}
		else if (!ClubLocal::IsDancer(Stage->Act.Who))
		{
			OutProgress = FMath::Clamp(static_cast<float>(Stage->PaidForReturn) / Stage->ReturnCost, 0.02f, 1.f);
			Line += FString::Printf(TEXT("   -   Dansöz için %d/%d"), Stage->PaidForReturn, Stage->ReturnCost);
		}
		else if (Stage->Act.bBored)
		{
			Line += TEXT("   -   Sıkıldı, gidecek!");
		}
		return FText::FromString(Line + More);
	}
	case ELook::Drink:
		if (const FRYClubDrinkRow* Drink = Stage->DrinkRow(Look.Index); Drink && !Mine)
		{
			return FText::FromString(Coins < Drink->Price ? FString::Printf(TEXT("%s %s: $%d lazım"), *Use, *Drink->DisplayName.ToString(), Drink->Price)
				: FString::Printf(TEXT("%s %s Al ($%d)"), *Use, *Drink->DisplayName.ToString(), Drink->Price));
		}
		break;
	case ELook::Seat:
		return FText::FromString(Stage->SeatedIn(Look.Index) ? FString(TEXT("Burası Dolu")) : Ride + TEXT(" Otur"));
	case ELook::Other:
		if (!bSeated)
		{
			return FText::GetEmpty();
		}
		break;
	default:
		break;
	}
	if (const FRYClubDrinkRow* Drink = Mine ? Stage->DrinkRow(Mine->Kind) : nullptr)
	{
		return FText::FromString(FString::Printf(TEXT("[SOL TIK] %s İç (%d/%d)   -   %s"), *Drink->DisplayName.ToString(), Mine->SipsLeft, Drink->Sips,
			bSeated ? *(Ride + TEXT(" Kalk")) : *(Use + TEXT(" Bırak"))));
	}
	return bSeated ? FText::FromString(Ride + TEXT(" Kalk")) : FText::GetEmpty();
}

// =====================================================================================================================
// Looks and sounds
// =====================================================================================================================

void AClubStage::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!GoAboard())
	{
		return;
	}
	if (HasAuthority())
	{
		WatchClock += DeltaSeconds;
		if (WatchClock >= 0.25f)
		{
			ServerWatch(WatchClock);
			WatchClock = 0.f;
		}
	}
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	ThrowAge += DeltaSeconds;
	ThanksAge += DeltaSeconds;
	const bool bShown = Boat->Voyage->IsBoatShown();
	if (!bShown)
	{
		if (Music->IsPlaying())
		{
			Music->Stop();
		}
		MusicOf = INDEX_NONE;
		bLooked = false;
		Flights.Reset();
		if (Glasses.Num() == 0)
		{
			return;
		}
	}
	else
	{
		UpdatePerformers(DeltaSeconds);
		UpdateBills(DeltaSeconds);
	}
	UpdateDrinks(DeltaSeconds);
}

void AClubStage::PlayAt(USoundBase* Sound, const FVector& At, float Volume, float Pitch) const
{
	if (Sound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, At, FRotator::ZeroRotator, Volume, Pitch, 0.f, CloseSounds);
	}
}

void AClubStage::UpdatePerformers(float DeltaSeconds)
{
	if (AClubRing* Ring = AClubRing::Get(this))
	{
		if (Ring->IsRunning())
		{
			Ring->UpdateBodies(DeltaSeconds); // G-363
			UpdateShow(GetMoment(), DeltaSeconds);
			return;
		}
		Ring->LeaveBodies();
	}
	const FClubMoment Now = GetMoment();
	const int32 Shown = static_cast<int32>(Now.Who);
	FVector Direction = FVector::ForwardVector;
	const FVector At = AlongWay(Now.Way, &Direction);
	const bool bWalks = Now.Step == FClubMoment::EStep::WalkingOff || Now.Step == FClubMoment::EStep::WalkingOn;
	// The dance turns a little to every side of the saloon
	const float Wanted = bWalks ? static_cast<float>((Now.Step == FClubMoment::EStep::WalkingOff ? Direction : -Direction).Rotation().Yaw)
		: Fit->StageYaw + (Now.Step == FClubMoment::EStep::Dancing && !Act.bBored ? 42.f * FMath::Sin(Now.Time * UE_TWO_PI / 24.f) : 0.f);
	ShownYaw = FRotator::NormalizeAxis(ShownYaw + FMath::FindDeltaAngleDegrees(ShownYaw, Wanted) * (1.f - FMath::Exp(-6.f * DeltaSeconds)));

	for (int32 i = 0; i < 2; ++i)
	{
		USkeletalMeshComponent* Body = Bodies[i];
		const bool bSee = i == Shown && Now.Step != FClubMoment::EStep::Empty && Body->GetSkeletalMeshAsset();
		if (Body->IsVisible() != bSee)
		{
			Body->SetVisibility(bSee);
			if (UCOMP_Avatar* Avatar = UCOMP_Avatar::Of(Body))
			{
				Avatar->SyncWithLeader(); // his clothes come and go with him, not a moment later
			}
		}
		if (!bSee)
		{
			continue;
		}
		Body->SetRelativeLocationAndRotation(At, FRotator(0.f, ShownYaw - 90.f, 0.f));
		UABP_ClubPerformer* Anim = Cast<UABP_ClubPerformer>(Body->GetAnimInstance());
		if (!Anim)
		{
			continue;
		}
		const UAnimSequence* Thanks = ThanksClips[i];
		if (UCOMP_Avatar* Avatar = UCOMP_Avatar::Of(Body))
		{
			const bool bThanks = Thanks && Now.Step == FClubMoment::EStep::Dancing && ThanksAge < Thanks->GetPlayLength();
			Avatar->SetBodyMood(bThanks ? ERYAvatarMood::Laugh : ERYAvatarMood::Smile, bThanks || !bWalks ? 0.8f : 0.4f);
		}
		if (Now.Step == FClubMoment::EStep::Leaving)
		{
			Anim->Show(LeaveClips[i], Now.Time, false, 0.2f);
		}
		else if (bWalks)
		{
			Anim->Show(WalkClips[i], Now.Time, true, 0.25f);
		}
		else if (Thanks && ThanksAge < Thanks->GetPlayLength() - 0.25f)
		{
			Anim->Show(ThanksClips[i], ThanksAge, false, 0.25f);
		}
		else if (Act.bBored && BoredClip && i == 0)
		{
			Anim->Show(BoredClip, Now.Time, true, 0.5f);
		}
		else
		{
			Anim->Show(DanceClips[i], Now.Time * ClubLocal::ClipBeat / ClubLocal::BeatOf(Now.Who), true, 0.35f);
		}
	}
	UpdateShow(Now, DeltaSeconds);
}

void AClubStage::UpdateShow(const FClubMoment& Now, float DeltaSeconds)
{
	const FVector Mid = GetActorTransform().TransformPosition(Podium + FVector(0.0, 0.0, 120.0));
	if (bLooked && Now.Step != LastStep && IsOpen())
	{
		if (Now.Step == FClubMoment::EStep::Leaving)
		{
			PlayAt(ScratchSound, Mid);
			PlayAt(ClubLocal::IsDancer(Now.Who) ? BooSound : CheerSound, Mid, 0.9f);
		}
		else if (Now.Step == FClubMoment::EStep::Empty)
		{
			PlayAt(DrumRollSound, Mid);
		}
		else if (Now.Step == FClubMoment::EStep::Dancing)
		{
			PlayAt(CheerSound, Mid);
		}
	}
	bLooked = true;
	LastStep = Now.Step;

	// The music starts where the server's clock has it, so that the steps fall on the beat on every machine
	const AClubRing* Ring = AClubRing::Get(this); // G-363: no music while they box
	const int32 Wanted = Now.Step == FClubMoment::EStep::Dancing && !(Ring && Ring->IsRunning()) ? static_cast<int32>(Now.Who) : INDEX_NONE;
	if (Wanted != MusicOf || Act.Since != MusicSince)
	{
		MusicOf = Wanted;
		MusicSince = Act.Since;
		if (Wanted == INDEX_NONE || !MusicLoops[Wanted])
		{
			Music->Stop();
		}
		else
		{
			Music->SetSound(MusicLoops[Wanted]);
			Music->SetVolumeMultiplier(MusicVolume);
			const USoundWave* Wave = Cast<USoundWave>(MusicLoops[Wanted]); // GetDuration() of a looping sound says "endless"
			Music->Play(FMath::Fmod(Now.Time, FMath::Max(1.f, Wave ? Wave->Duration : 0.f)));
		}
	}

	const bool bDances = Now.Step == FClubMoment::EStep::Dancing;
	LightMix = FMath::FInterpTo(LightMix, ClubLocal::IsDancer(Now.Who) ? 0.f : 1.f, DeltaSeconds, 3.f);
	const float OnBeat = bDances ? 1.f - 0.35f * FMath::Fmod(Now.Time, ClubLocal::BeatOf(Now.Who)) / ClubLocal::BeatOf(Now.Who) : 0.3f;
	static const FLinearColor Colors[2][MaxStageLights] = {
		{ FLinearColor(1.f, 0.68f, 0.7f), FLinearColor(1.f, 0.82f, 0.58f), FLinearColor(0.75f, 0.6f, 1.f) },
		{ FLinearColor(0.7f, 1.f, 0.55f), FLinearColor(1.f, 0.72f, 0.38f), FLinearColor(0.4f, 0.85f, 1.f) } };
	for (int32 i = 0; i < FMath::Min(Fit->StageLights.Num(), MaxStageLights); ++i)
	{
		StageLights[i]->SetVisibility(true);
		StageLights[i]->SetIntensity(StageLumens * OnBeat);
		StageLights[i]->SetLightColor(FMath::Lerp(Colors[0][i], Colors[1][i], LightMix));
	}
}

// ---- money

FTransform AClubStage::BillAtRest(int32 Bill) const
{
	if (const AClubRing* Ring = AClubRing::Get(this); Ring && Ring->IsRunning())
	{
		return Ring->BowlBill(Bill); // G-363: into the bowl under the gong
	}
	FRandomStream R(Bill * 7919 + 13);
	const double Far = FMath::Sqrt(R.FRandRange(0.03f, 1.f)) * (Fit->StageRadius - 14.f);
	const double Round = R.FRandRange(0.f, UE_TWO_PI);
	return FTransform(FRotator(R.FRandRange(-7.f, 7.f), R.FRandRange(0.f, 360.f), R.FRandRange(-7.f, 7.f)),
		Podium + FVector(Far * FMath::Cos(Round), Far * FMath::Sin(Round), R.FRandRange(0.8f, 2.2f)));
}

void AClubStage::UpdateBills(float DeltaSeconds)
{
	const int32 Num = Bills->GetInstanceCount();
	if (Num == 0 || (Flights.Num() == 0 && BillsShown == BillsThrown))
	{
		return;
	}
	BillsShown = BillsThrown;
	const FTransform Gone(FQuat::Identity, Podium, FVector::ZeroVector);
	TArray<FTransform, TInlineAllocator<100>> Places;
	Places.Init(Gone, Num);
	for (int32 Bill = FMath::Max(0, BillsThrown - Num); Bill < BillsThrown; ++Bill)
	{
		Places[Bill % Num] = BillAtRest(Bill);
	}
	for (int32 i = Flights.Num() - 1; i >= 0; --i)
	{
		FFlight& F = Flights[i];
		F.Age += DeltaSeconds;
		if (F.Age >= ClubLocal::FlightSeconds)
		{
			BillsShown = -1; // once more, at rest or taken along
			Flights.RemoveAtSwap(i);
			continue;
		}
		if (F.Age < 0.f)
		{
			Places[F.Bill % Num] = Gone;
			continue;
		}
		// Up in a bow, then fluttering down
		const float T = F.Age / ClubLocal::FlightSeconds;
		const FTransform Rest = BillAtRest(F.Bill);
		FVector At = FMath::Lerp(F.From, Rest.GetLocation(), static_cast<double>(1.f - FMath::Square(1.f - T)));
		At.Z = FMath::Lerp(F.From.Z, Rest.GetLocation().Z, static_cast<double>(T * T)) + 75.0 * FMath::Sin(UE_PI * T);
		At.X += 9.0 * FMath::Sin(T * 15.f + F.Bill) * T * (1.f - T) * 4.f;
		const FRotator Tumble((1.f - T) * 540.f * ((F.Bill % 2) ? 1.f : -1.f), F.Bill * 77.f + T * 260.f, (1.f - T) * 400.f);
		Places[F.Bill % Num] = FTransform(FQuat::Slerp(Tumble.Quaternion(), Rest.GetRotation(), FMath::Square(T)), At);
	}
	Bills->BatchUpdateInstancesTransforms(0, TArray<FTransform>(Places), false, true, true);
}

void AClubStage::Multicast_Fx_Implementation(ACH_Prisoner* Who, EClubFx Fx, uint8 Kind, int32 FirstBill)
{
	if (!URYTactileFX::ShowsCosmetics(this) || !Fit || !IsValid(Who))
	{
		return;
	}
	const bool bOwnView = Who->IsLocallyControlled() && !Who->IsThirdPerson();
	const auto OneOf = [](const TArray<TObjectPtr<USoundBase>>& From) -> USoundBase* { return From.Num() > 0 ? From[FMath::RandHelper(From.Num())].Get() : nullptr; };
	FVector Eye, End;
	Who->GetInteractionTrace(Eye, End);
	switch (Fx)
	{
	case EClubFx::Toss:
	{
		const FVector Hand = bOwnView || !Who->GetMesh() ? Eye + (End - Eye).GetSafeNormal() * 48.0 - FVector(0.0, 0.0, 8.0) : Who->GetMesh()->GetSocketLocation(ClubLocal::HandBone) + FVector(0.0, 0.0, 20.0);
		for (int32 i = 0; i < BillsPerToss; ++i)
		{
			FFlight& F = Flights.AddDefaulted_GetRef();
			F.Bill = FirstBill + i;
			F.From = GetActorTransform().InverseTransformPosition(Hand);
			// On his own screen the hand threw as he pressed the key, on the others' it starts now
			F.Age = -(bOwnView ? FMath::Max(0.05f, ClubLocal::LetGo - ThrowAge) : ClubLocal::LetGo) - i * ClubLocal::FlightGap;
		}
		Who->PlayOneShot(TossClip);
		PlayAt(OneOf(FlickSounds), Hand);
		if (ThanksAge > ClubLocal::ThanksEvery)
		{
			ThanksAge = -0.7f; // when the notes arrive
			PlayAt(JingleSound, GetPerformerLocation() + FVector(0.0, 0.0, 100.0), 0.8f);
		}
		break;
	}
	case EClubFx::Buy:
		PlayAt(DrinkRow(Kind) && DrinkRow(Kind)->bFizzy ? FizzSound : PourSound, Eye + FVector(0.0, 0.0, -30.0));
		break;
	case EClubFx::Sip:
	case EClubFx::Burp:
	{
		if (FGlass* Glass = GlassOf(Who); Glass && !(bOwnView && Glass->SipAge < SipSeconds * 0.6f))
		{
			Glass->SipAge = 0.f;
		}
		Who->PlayOneShot(DrinkClip);
		const auto Later = [this, Who](USoundBase* Sound, float Wait, float Volume)
		{
			TWeakObjectPtr<ACH_Prisoner> Weak(Who);
			FTimerHandle Timer;
			GetWorldTimerManager().SetTimer(Timer, FTimerDelegate::CreateWeakLambda(this, [this, Weak, Sound, Volume]()
			{
				if (Weak.IsValid())
				{
					PlayAt(Sound, Weak->GetPawnViewLocation(), Volume, FMath::FRandRange(0.9f, 1.1f));
				}
			}), Wait, false);
		};
		Later(OneOf(GulpSounds), SipSeconds * 0.45f, 0.8f); // where the clip swallows
		Later(OneOf(GulpSounds), SipSeconds * 0.575f, 0.7f);
		if (Fx == EClubFx::Burp)
		{
			Later(OneOf(BurpSounds), SipSeconds * 0.95f, 1.f);
		}
		break;
	}
	case EClubFx::PutDown:
		PlayAt(GlassDownSound, Eye + FVector(0.0, 0.0, -60.0), 0.8f);
		break;
	}
}

// ---- glasses

AClubStage::FGlass* AClubStage::GlassOf(const ACH_Prisoner* Who)
{
	return Glasses.FindByPredicate([Who](const FGlass& G) { return G.Who.Get() == Who; });
}

void AClubStage::HoldInHand(ACH_Prisoner* Who, UStaticMeshComponent* Thing, bool& bInView, float GripHeight, float T)
{
	const bool bOwnView = Who->IsLocallyControlled() && !Who->IsThirdPerson();
	const FVector Fist(0.0, 0.0, GripHeight);
	if (bInView != bOwnView)
	{
		bInView = bOwnView;
		Thing->AttachToComponent(bOwnView ? static_cast<USceneComponent*>(Who->FirstPersonCamera) : Who->GetMesh(), FAttachmentTransformRules::KeepWorldTransform, bOwnView ? NAME_None : ClubLocal::HandBone);
	}
	// 0: in front of him, 1: at the mouth
	const float Up = FMath::SmoothStep(0.f, 0.28f, T) * (1.f - FMath::SmoothStep(0.68f, 1.f, T));
	if (bOwnView)
	{
		const float Sway = FMath::Clamp(static_cast<float>(Who->GetVelocity().Size2D()) / 300.f, 0.f, 1.f) * FMath::Sin(Who->GetWorld()->GetTimeSeconds() * 9.f) * 0.5f;
		const FVector At = FMath::Lerp(FVector(37.0, 16.0, -25.0 + Sway), FVector(34.0, 2.0, -7.0), static_cast<double>(Up));
		const FTransform InView(FRotator(FMath::Lerp(3.f, 112.f, Up), -6.f * (1.f - Up), FMath::Lerp(4.f, 15.f, Up)), At);
		Thing->SetRelativeLocationAndRotation(InView.GetLocation(), InView.GetRotation());
		if (Who->FirstPersonHands)
		{
			Who->FirstPersonHands->HoldInFist(FTransform(InView.GetRotation(), InView.TransformPosition(Fist)), 1.f, false, ClubLocal::GlassRadius);
		}
		return;
	}
	FTransform Grip;
	if (FRYHandRig::BodyGrip(Who->GetMesh()->GetSkeletalMeshAsset(), Grip))
	{
		// Upright in the fist, as far as the wrist can do that; at the mouth it tilts with the hand
		const FTransform Hand = Grip * Who->GetMesh()->GetSocketTransform(ClubLocal::HandBone);
		const FQuat Held = Hand.GetRotation().GetNormalized();
		FVector Axis;
		float Angle = 0.f;
		FQuat::FindBetweenNormals(Held.GetUpVector(), FVector::UpVector).ToAxisAndAngle(Axis, Angle);
		const FQuat Turn = FQuat(Axis, FMath::Min(Angle, FMath::DegreesToRadians(50.f)) * (1.f - Up)) * Held;
		Thing->SetWorldLocationAndRotation(Hand.GetLocation() - Turn.RotateVector(Fist), Turn);
	}
}

void AClubStage::UpdateDrinks(float DeltaSeconds)
{
	for (int32 i = Glasses.Num() - 1; i >= 0; --i)
	{
		const ACH_Prisoner* Who = Glasses[i].Who.Get();
		const FClubDrink* Still = Who ? Drinks.FindByPredicate([Who](const FClubDrink& D) { return D.Who == Who; }) : nullptr;
		if (!Still || Still->Kind != Glasses[i].Kind || !Glasses[i].Glass.IsValid())
		{
			if (Glasses[i].Liquid.IsValid())
			{
				Glasses[i].Liquid->DestroyComponent();
			}
			if (Glasses[i].Glass.IsValid())
			{
				Glasses[i].Glass->DestroyComponent();
			}
			Glasses.RemoveAtSwap(i);
		}
	}
	for (const FClubDrink& D : Drinks)
	{
		ACH_Prisoner* Who = D.Who;
		const FRYClubDrinkRow* Drink = DrinkRow(D.Kind);
		if (!IsValid(Who) || !Drink || !Who->GetMesh())
		{
			continue;
		}
		const bool bOwnView = Who->IsLocallyControlled() && !Who->IsThirdPerson();
		FGlass* G = GlassOf(Who);
		if (!G)
		{
			G = &Glasses.AddDefaulted_GetRef();
			G->Who = Who;
			G->Kind = D.Kind;
			auto Make = [this](UStaticMesh* Mesh)
			{
				UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
				C->SetStaticMesh(Mesh);
				C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				C->SetCastShadow(false);
				C->SetUsingAbsoluteScale(true);
				C->RegisterComponent();
				return C;
			};
			G->Glass = Make(Drink->Mesh);
			if (Drink->Liquid)
			{
				G->Liquid = Make(Drink->Liquid);
				G->Liquid->SetUsingAbsoluteScale(false);
				G->Liquid->AttachToComponent(G->Glass.Get(), FAttachmentTransformRules::KeepRelativeTransform);
				G->Liquid->SetRelativeLocation(FVector(0.0, 0.0, Drink->LiquidBottom));
			}
			G->bInView = !bOwnView; // hangs it up below
			G->Level = static_cast<float>(D.SipsLeft) / FMath::Max(1, Drink->Sips);
		}
		G->SipAge += DeltaSeconds;
		// It gets empty while it is at the mouth
		const float Full = static_cast<float>(D.SipsLeft) / FMath::Max(1, Drink->Sips);
		if (G->SipAge > SipSeconds * 0.35f)
		{
			G->Level = FMath::FInterpConstantTo(G->Level, Full, DeltaSeconds, 0.8f);
		}
		if (G->Liquid.IsValid())
		{
			G->Liquid->SetVisibility(G->Level > 0.03f);
			G->Liquid->SetRelativeScale3D(FVector(1.0, 1.0, FMath::Max(0.03f, G->Level)));
		}
		HoldInHand(Who, G->Glass.Get(), G->bInView, Drink->GripHeight, G->SipAge / FMath::Max(0.1f, SipSeconds));
	}

	// The notes in the own fist until they fly
	const ACH_Prisoner* Throws = Thrower.Get();
	if (Throws && ThrowAge < ClubLocal::ThrowSeconds && Throws->FirstPersonHands && !Throws->IsThirdPerson() && !DrinkOf(Throws) && !UCOMP_Smoking::Smokes(Throws) && Throws->GetEquippedToolSlot() == 0)
	{
		const float Back = FMath::SmoothStep(0.f, ClubLocal::LetGo * 0.55f, ThrowAge) * (1.f - FMath::SmoothStep(ClubLocal::LetGo * 0.55f, ClubLocal::LetGo, ThrowAge));
		const float Out = FMath::SmoothStep(ClubLocal::LetGo * 0.55f, ClubLocal::LetGo, ThrowAge) * (1.f - FMath::SmoothStep(ClubLocal::LetGo * 1.4f, ClubLocal::ThrowSeconds, ThrowAge));
		const FVector At = FVector(36.0, 17.0, -27.0) + FVector(-7.0, 2.0, 10.0) * Back + FVector(17.0, -7.0, 17.0) * Out;
		Throws->FirstPersonHands->HoldInFist(FTransform(FRotator(35.f * Back - 40.f * Out, -10.f, 0.f), At), 1.f, false, 0.8f);
	}
}
