#include "Activities/TableTea.h"

#include "Activities/ClubStage.h"
#include "Activities/DormCanteen.h"
#include "Activities/SeatedGameTable.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Smoking.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"

namespace TeaLocal
{
	/** Every one of every world in this process */
	TArray<TWeakObjectPtr<ATableTea>> All;

	/** Its waist, where the fist closes round it (cm over the saucer) */
	constexpr float GripHeight = 5.f;
	/** The middle of the glass, and half of what is pointed at */
	constexpr double Middle = 5.6;
	const FVector BoxHalf(4.6, 4.6, 5.4);
	/** The one of these shares of a sip in which it goes down */
	constexpr float Gulp = 0.45f;
	/** Which of ASeatedGameTable::Wisps rises from the glass of a stool (LayTheTable: tea, ashtray, tea, tea, ashtray, tea) */
	constexpr int32 WispOf[] = { 0, 2, 3, 5 };
	constexpr float WispThick = 0.8f;

	/** Null when it is not there yet: leaves a gap, not an error at every start */
	template <typename T>
	T* Load(const TCHAR* Path)
	{
		return FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(FString(Path))) ? LoadObject<T>(nullptr, Path) : nullptr;
	}

	float Ramp(float T, float From, float To)
	{
		return FMath::SmoothStep(From, To, T);
	}
}

ATableTea::ATableTea()
{
	bReplicates = true;
	SetNetUpdateFrequency(5.f);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false; // only while a glass moves or gets lower
	SetCanBeDamaged(false);
	for (uint8& Level : Levels)
	{
		Level = 1;
	}
	for (uint8& Drink : Drinks)
	{
		Drink = 0;
	}

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);
	for (int32 i = 0; i < NumGlasses; ++i)
	{
		UBoxComponent* Box = CreateDefaultSubobject<UBoxComponent>(*FString::Printf(TEXT("Glass%d"), i));
		Box->SetupAttachment(Root);
		Box->SetBoxExtent(TeaLocal::BoxHalf);
		Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Box->SetCollisionResponseToAllChannels(ECR_Ignore);
		Box->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		Box->SetGenerateOverlapEvents(false);
		Box->SetCanEverAffectNavigation(false);
		Boxes.Add(Box);
	}
	Cups.SetNum(NumGlasses);

	GlassMesh = TeaLocal::Load<UStaticMesh>(TEXT("/Game/Art/Props/YardTables/SM_Yard_Tea.SM_Yard_Tea"));
	LevelLook = TeaLocal::Load<UMaterialInterface>(TEXT("/Game/Art/Props/YardTables/M_Yard_TeaLevel.M_Yard_TeaLevel"));
	ShellLook = TeaLocal::Load<UMaterialInterface>(TEXT("/Game/Art/Props/YardTables/M_Yard_TeaShell.M_Yard_TeaShell"));
	DrinkClip = TeaLocal::Load<UAnimSequence>(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Drink.Anim_Prisoner_V3_Drink"));
	GulpSounds = { TeaLocal::Load<USoundBase>(TEXT("/Game/Audio/Club/SFX_Club_Gulp_01.SFX_Club_Gulp_01")), TeaLocal::Load<USoundBase>(TEXT("/Game/Audio/Club/SFX_Club_Gulp_02.SFX_Club_Gulp_02")) };
	PutDownSound = TeaLocal::Load<USoundBase>(TEXT("/Game/Audio/Club/SFX_Club_GlassDown.SFX_Club_GlassDown"));
	CloseSounds = TeaLocal::Load<USoundAttenuation>(TEXT("/Game/Audio/Club/ATT_Club_Close.ATT_Club_Close"));
}

void ATableTea::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ATableTea, Table);
	DOREPLIFETIME(ATableTea, Levels);
	DOREPLIFETIME(ATableTea, Drinks);
}

void ATableTea::BeginPlay()
{
	Super::BeginPlay();
	TeaLocal::All.AddUnique(this);
	SetUp();
	if (HasAuthority())
	{
		GetWorldTimerManager().SetTimer(LostTimer, this, &ATableTea::CheckLost, 5.f, true);
	}
}

void ATableTea::EndPlay(const EEndPlayReason::Type Reason)
{
	GetWorldTimerManager().ClearTimer(LostTimer);
	TeaLocal::All.RemoveAll([this](const TWeakObjectPtr<ATableTea>& T) { return !T.IsValid() || T.Get() == this; });
	Super::EndPlay(Reason);
}

void ATableTea::OnRep_Table()
{
	SetUp();
}

void ATableTea::OnRep_Levels()
{
	WakeUp();
}

void ATableTea::SetUp()
{
	if (bSetUp || !IsValid(Table))
	{
		return; // a guest may get it before its table: OnRep_Table
	}
	bSetUp = true;
	const int32 Full = ADormCanteen::SipsOfTea(this);
	for (int32 i = 0; i < NumGlasses; ++i)
	{
		Boxes[i]->SetWorldLocationAndRotation(GlassAt(*Table, i).TransformPosition(FVector(0.0, 0.0, TeaLocal::Middle)), Table->GetActorQuat());
		// Whoever joins finds them as they are
		Shown[i].bGone = Levels[i] == Away;
		Shown[i].Level = Shown[i].bGone ? 0.f : FMath::Clamp(static_cast<float>(Levels[i]) / Full, 0.f, 1.f);
	}
	WakeUp();
}

// =====================================================================================================================
// Which table, which glass
// =====================================================================================================================

void ATableTea::LayOn(ASeatedGameTable* On)
{
	UWorld* World = On ? On->GetWorld() : nullptr;
	if (!World || !On->HasAuthority() || !On->Teas || !On->Teas->GetStaticMesh() || Of(On))
	{
		return;
	}
	const FTransform At(On->GetActorQuat(), On->GetActorLocation());
	ATableTea* Tea = World->SpawnActorDeferred<ATableTea>(ATableTea::StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (Tea)
	{
		Tea->Table = On;
		for (uint8& Level : Tea->Levels)
		{
			Level = static_cast<uint8>(ADormCanteen::SipsOfTea(On));
		}
		for (uint8& Drink : Tea->Drinks)
		{
			Drink = static_cast<uint8>(FMath::Max(0, ADormCanteen::FirstDrink(On)));
		}
		Tea->FinishSpawning(At);
	}
}

ATableTea* ATableTea::Of(const ASeatedGameTable* On)
{
	for (const TWeakObjectPtr<ATableTea>& T : TeaLocal::All)
	{
		if (On && T.IsValid() && T->Table == On)
		{
			return T.Get();
		}
	}
	return nullptr;
}

FTransform ATableTea::GlassAt(const ASeatedGameTable& On, int32 Seat)
{
	// As ASeatedGameTable::LayTheTable puts it; a dedicated server has no instances to ask
	return FTransform(FRotator(0.f, 35.f + ASeatedGameTable::Messy(Seat, 23) * 55.f, 0.f), FVector(On.TeaSpot, ASeatedGameTable::ClothHeight)) * ASeatedGameTable::SeatFrame(Seat) * On.GetActorTransform();
}

FTransform ATableTea::TrayAt(const ASeatedGameTable& On, int32 Seat)
{
	return FTransform(FRotator(0.f, 150.f + ASeatedGameTable::Messy(Seat, 24) * 40.f, 0.f), FVector(On.AshtraySpot, ASeatedGameTable::ClothHeight)) * ASeatedGameTable::SeatFrame(Seat) * On.GetActorTransform();
}

int32 ATableTea::SipsBefore(const ACH_Prisoner* Prisoner)
{
	const ASeatedGameTable* On = ASeatedGameTable::SatOn(Prisoner);
	const ATableTea* Tea = Of(On);
	const int32 Seat = Tea ? On->SeatOf(Prisoner) : INDEX_NONE;
	return Seat >= 0 && Seat < NumGlasses && Tea->Levels[Seat] != Away ? Tea->Levels[Seat] : INDEX_NONE;
}

bool ATableTea::CanSip(const ACH_Prisoner* Prisoner)
{
	const ASeatedGameTable* On = ASeatedGameTable::SatOn(Prisoner);
	const ATableTea* Tea = Of(On);
	return SipsBefore(Prisoner) > 0 && Tea->Shown[On->SeatOf(Prisoner)].SipAge >= Tea->SipSeconds;
}

FString ATableTea::NameBefore(const ACH_Prisoner* Prisoner)
{
	const ASeatedGameTable* On = ASeatedGameTable::SatOn(Prisoner);
	const FRYCanteenRow* Row = SipsBefore(Prisoner) != INDEX_NONE ? ADormCanteen::DrinkRow(On, Of(On)->Drinks[On->SeatOf(Prisoner)]) : nullptr;
	return Row ? Row->DisplayName.ToString() : FString(TEXT("Çay"));
}

FLinearColor ATableTea::ColorOf(int32 Glass) const
{
	const FRYCanteenRow* Row = ADormCanteen::DrinkRow(this, Drinks[Glass]);
	return Row ? Row->DrinkColor : FLinearColor::Black;
}

bool ATableTea::FindAshtray(const ACH_Prisoner* Prisoner, FTransform& OutTray)
{
	const ASeatedGameTable* Mine = ASeatedGameTable::SatOn(Prisoner);
	if (!Prisoner || (!Mine && Prisoner->IsSeated()))
	{
		return false;
	}
	const FVector From = Mine ? Prisoner->GetSeat()->GetComponentLocation() : Prisoner->GetActorLocation();
	double Best = TNumericLimits<double>::Max();
	for (const TWeakObjectPtr<ATableTea>& T : TeaLocal::All)
	{
		const ASeatedGameTable* On = T.IsValid() && T->GetWorld() == Prisoner->GetWorld() ? T->Table.Get() : nullptr;
		for (int32 i = 0; On && (!Mine || On == Mine) && i < NumGlasses; i += 2)
		{
			const FTransform At = TrayAt(*On, i);
			const double Far = FVector::DistSquared2D(At.GetLocation(), From);
			if (Far < Best && (Mine || (Far < FMath::Square(T->TrayReach) && FMath::Abs(At.GetLocation().Z - From.Z) < 150.0)))
			{
				Best = Far;
				OutTray = At;
			}
		}
	}
	return Best < TNumericLimits<double>::Max();
}

ATableTea::EDo ATableTea::WhatFor(const ACH_Prisoner* Who, int32& OutGlass) const
{
	OutGlass = INDEX_NONE;
	if (!IsValid(Table) || !Who || Who->IsSeated())
	{
		return EDo::Nothing;
	}
	FVector Eye, End;
	Who->GetInteractionTrace(Eye, End);
	double Nearest = 10.0;
	for (int32 i = 0; i < NumGlasses; ++i)
	{
		const double Off = FMath::PointDistToLine(GlassAt(*Table, i).TransformPosition(FVector(0.0, 0.0, TeaLocal::Middle)), End - Eye, Eye);
		if (Off < Nearest)
		{
			Nearest = Off;
			OutGlass = i;
		}
	}
	if (OutGlass == INDEX_NONE)
	{
		return EDo::Nothing;
	}
	const bool bHolds = ADormCanteen::HoldsGlass(Who);
	if (Levels[OutGlass] == Away)
	{
		return bHolds ? EDo::Put : EDo::Nothing;
	}
	// Nobody takes a full one from under the nose of whoever sits there. G-182: a cigarette is no hindrance, it goes out of his hand by itself
	const bool bTakes = !bHolds && (Levels[OutGlass] == 0 || !Table->Sitters[OutGlass]) && ADormCanteen::Get(this) && ADormCanteen::CanHold(Who)
		&& !ADormCanteen::TreatOf(Who) && !AClubStage::DrinkOf(Who);
	return bTakes ? EDo::Take : EDo::Nothing;
}

ERYUse ATableTea::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	int32 Glass;
	return WhatFor(Cast<ACH_Prisoner>(Who), Glass) != EDo::Nothing || !IsValid(Table) ? ERYUse::Take : IInteractableInterface::Execute_GetUseKind(Table, Who, Hit);
}

ERYHandGesture ATableTea::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	int32 Glass;
	return WhatFor(Cast<ACH_Prisoner>(Who), Glass) != EDo::Nothing ? ERYHandGesture::Grab : ERYHandGesture::None;
}

FText ATableTea::GetInteractPrompt_Implementation() const
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const ACH_Prisoner* Who = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	int32 Glass;
	switch (WhatFor(Who, Glass))
	{
	case EDo::Take:
	{
		const FRYCanteenRow* Row = ADormCanteen::DrinkRow(this, Drinks[Glass]);
		return RYUseKeys::Line(ERYUse::Take, (UCOMP_Smoking::Smokes(Who) ? FString(TEXT("Sigarayı Bırak, ")) : FString())
			+ (Levels[Glass] == 0 ? FString(TEXT("Boş Bardağı Al (kantinde doldurulur)")) : (Row ? Row->DisplayName.ToString() : FString(TEXT("Çay"))) + TEXT(" Bardağını Al")));
	}
	case EDo::Put:  return RYUseKeys::Line(ERYUse::Take, TEXT("Bardağı Masaya Koy"));
	default:
		if (Glass != INDEX_NONE && Levels[Glass] == 0 && (ADormCanteen::TreatOf(Who) || AClubStage::DrinkOf(Who)))
		{
			return FText::FromString(ADormCanteen::HoldsGlass(Who) ? TEXT("Elinde zaten bir bardak var") : TEXT("Bardağı almak için önce elindekini bitir ya da bırak"));
		}
		return IsValid(Table) ? IInteractableInterface::Execute_GetInteractPrompt(Table) : FText::GetEmpty();
	}
}

FString ATableTea::GetLevelsText() const
{
	FString Line;
	for (const uint8 Level : Levels)
	{
		Line += FString::Printf(TEXT("%s%d"), Line.IsEmpty() ? TEXT("") : TEXT(" "), Level == Away ? -1 : static_cast<int32>(Level));
	}
	return Line;
}

// =====================================================================================================================
// Server
// =====================================================================================================================

void ATableTea::Changed()
{
	ForceNetUpdate();
	OnRep_Levels(); // the host's own screen
}

void ATableTea::ServerSip(ACH_Prisoner* Prisoner)
{
	// Who: whoever sits at this table, and only from the glass of his own stool. How far: he sits before it. How often: one sip per SipSeconds.
	const int32 Seat = IsValid(Table) ? Table->SeatOf(Prisoner) : INDEX_NONE;
	const double Now = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || Seat < 0 || Seat >= NumGlasses || Levels[Seat] == 0 || Levels[Seat] == Away || Now < NextSip[Seat] || Prisoner->IsTased())
	{
		return;
	}
	NextSip[Seat] = Now + SipSeconds * 0.95f;
	--Levels[Seat];
	Multicast_Sip(Prisoner, static_cast<uint8>(Seat));
	Changed();
}

bool ATableTea::ServerPutOn(const ACH_Prisoner* Prisoner, uint8 Sips, uint8 Drink)
{
	// Who, how far, how often: ADormCanteen::ServerWatch asks for whoever sits there with a glass in his hand
	const ASeatedGameTable* On = ASeatedGameTable::SatOn(Prisoner);
	ATableTea* Tea = Of(On);
	const int32 Seat = Tea && Tea->HasAuthority() ? On->SeatOf(Prisoner) : INDEX_NONE;
	for (int32 i = 0; Seat != INDEX_NONE && i < NumGlasses; ++i)
	{
		const int32 Glass = (Seat + i) % NumGlasses; // his own saucer first
		if (Tea->Levels[Glass] == Away)
		{
			Tea->Levels[Glass] = Sips;
			Tea->Drinks[Glass] = Drink;
			Tea->Changed();
			return true;
		}
	}
	return false;
}

void ATableTea::Interact_Implementation(AController* Interactor)
{
	// Who: the caller's own body on its feet, with free hands or a glass in them. How far: Reach from the body the server has; which glass the
	// server finds on its own line of sight. How often: each glass twice a second.
	ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	int32 Glass = INDEX_NONE;
	const EDo Do = HasAuthority() ? WhatFor(Prisoner, Glass) : EDo::Nothing;
	if (Do == EDo::Nothing)
	{
		if (HasAuthority() && IsValid(Table))
		{
			IInteractableInterface::Execute_Interact(Table, Interactor); // he meant the table
		}
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	ADormCanteen* Canteen = ADormCanteen::Get(this);
	if (!Canteen || Now < NextTake[Glass] || FVector::Dist(Prisoner->GetActorLocation(), Boxes[Glass]->GetComponentLocation()) > Reach)
	{
		return;
	}
	NextTake[Glass] = Now + 0.5;
	if (Do == EDo::Take)
	{
		Prisoner->GetSmokingComponent()->ServerFreeHand();
		if (Canteen->ServerGiveGlass(Prisoner, Levels[Glass], Drinks[Glass]))
		{
			Levels[Glass] = Away;
			Changed();
		}
	}
	else if (const int32 Sips = Canteen->ServerTakeGlass(Prisoner, &Drinks[Glass]); Sips != INDEX_NONE)
	{
		Levels[Glass] = static_cast<uint8>(Sips);
		Changed();
	}
}

void ATableTea::CheckLost()
{
	if (!IsValid(Table))
	{
		Destroy();
		return;
	}
	// One that is in nobody's hand and lies nowhere any more (he left the game with it) stands on its saucer again, empty
	const ADormCanteen* Canteen = ADormCanteen::Get(this);
	int32 Gone = 0;
	for (const TWeakObjectPtr<ATableTea>& T : TeaLocal::All)
	{
		for (int32 i = 0; T.IsValid() && T->GetWorld() == GetWorld() && i < NumGlasses; ++i)
		{
			Gone += T->Levels[i] == Away ? 1 : 0;
		}
	}
	uint8* Mine = nullptr;
	for (uint8& Level : Levels)
	{
		Mine = !Mine && Level == Away ? &Level : Mine;
	}
	LostFor = Mine && Gone > (Canteen ? Canteen->NumGlasses() : 0) ? LostFor + 1 : 0;
	if (LostFor >= 2)
	{
		LostFor = 0;
		*Mine = 0;
		Changed();
	}
}

// =====================================================================================================================
// Looks and sounds
// =====================================================================================================================

void ATableTea::PlayAt(USoundBase* Sound, const FVector& At, float Volume) const
{
	if (Sound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, At, FRotator::ZeroRotator, Volume, FMath::FRandRange(0.94f, 1.06f), 0.f, CloseSounds);
	}
}

void ATableTea::DressGlass(UStaticMeshComponent* Glass, float Level, const FLinearColor& Color)
{
	const ATableTea* Mine = GetDefault<ATableTea>();
	if (!Glass || !Mine->GlassMesh || Glass->GetStaticMesh() != Mine->GlassMesh)
	{
		return;
	}
	if (Mine->LevelLook && Glass->GetMaterial(0) != Mine->LevelLook)
	{
		Glass->SetMaterial(0, Mine->LevelLook);
		Glass->SetMaterial(1, Mine->ShellLook);
	}
	const TArray<float>& Old = Glass->GetCustomPrimitiveData().Data;
	if (Old.Num() < 6 || Old[2] != 1.f || FMath::Abs(Old[0] - Level) > 0.002f || Old[3] != Color.R || Old[4] != Color.G || Old[5] != Color.B)
	{
		Glass->SetCustomPrimitiveDataFloat(0, Level);
		Glass->SetCustomPrimitiveDataFloat(2, 1.f); // without the saucer
		Glass->SetCustomPrimitiveDataVector3(3, FVector(Color.R, Color.G, Color.B));
	}
}

void ATableTea::Multicast_Sip_Implementation(ACH_Prisoner* Who, uint8 Glass)
{
	if (!URYTactileFX::ShowsCosmetics(this) || !IsValid(Who) || Glass >= NumGlasses)
	{
		return;
	}
	FShown& Its = Shown[Glass];
	Its.Who = Who;
	Its.SipAge = 0.f;
	Its.Step = 0;
	ASeatedGameTable::PlayClip(Who, DrinkClip);
	WakeUp();
}

void ATableTea::ShowOnTable(int32 Glass, float Level, bool bGone)
{
	UInstancedStaticMeshComponent* Glasses = Table->Teas;
	if (Glasses->NumCustomDataFloats < 5)
	{
		// While the table is laid, not at the first sip: the new look of the glasses is not to cost anything in the middle of a game
		if (LevelLook && ShellLook)
		{
			Glasses->SetMaterial(0, LevelLook);
			Glasses->SetMaterial(1, ShellLook);
		}
		Glasses->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid; // the tea does not make new shadows all the time
		Glasses->SetNumCustomDataFloats(5);
		for (int32 i = 0; i < NumGlasses; ++i)
		{
			Glasses->SetCustomData(i, { 1.f, 0.f, 0.f, 0.f, 0.f }, true);
		}
	}
	const FLinearColor Color = ColorOf(Glass);
	Glasses->SetCustomData(Glass, { Level, bGone ? 1.f : 0.f, Color.R, Color.G, Color.B }, true);
	const float Thick = bGone || Level <= 0.01f ? 0.f : TeaLocal::WispThick * FMath::Lerp(0.35f, 1.f, Level);
	Table->Wisps->SetCustomDataValue(TeaLocal::WispOf[Glass], 2, Thick, true); // no steam over an empty saucer
}

void ATableTea::PlaceCup(int32 Glass)
{
	FShown& Its = Shown[Glass];
	ACH_Prisoner* Who = Its.Who.Get();
	UStaticMeshComponent* Cup = Cups[Glass];
	if (!Cup)
	{
		Cup = NewObject<UStaticMeshComponent>(this);
		Cup->SetStaticMesh(GlassMesh);
		Cup->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Cup->SetCastShadow(false);
		Cup->SetUsingAbsoluteScale(true); // the bones have a scale of 100
		Cup->SetCanEverAffectNavigation(false);
		Cup->RegisterComponent();
		Cups[Glass] = Cup;
		Its.bInView = true; // HoldInHand hangs it onto the hand
	}
	using TeaLocal::Ramp;
	const float T = Its.SipAge / SipSeconds;
	const FTransform Saucer = GlassAt(*Table, Glass);
	FTransform At;
	if (Who->IsLocallyControlled() && !Who->IsThirdPerson())
	{
		// G-142: at the table he sees no hands of his own. The glass comes up before him, tips towards him and goes back
		const FTransform Eye = FTransform(Table->GetSeatLook(Who), Table->GetSeatEye()) * Who->GetSeat()->GetComponentTransform();
		const float Up = Ramp(T, 0.f, 0.3f) * (1.f - Ramp(T, 0.7f, 1.f)), Sipping = Ramp(T, 0.28f, 0.42f) * (1.f - Ramp(T, 0.6f, 0.74f));
		const FVector Near = Eye.TransformPositionNoScale(FMath::Lerp(FVector(29.0, 8.0, -9.0), FVector(27.0, 6.0, -7.5), static_cast<double>(Sipping)));
		const FQuat Tipped = FQuat(Eye.GetUnitAxis(EAxis::Y), -FMath::DegreesToRadians(FMath::Lerp(4.f, 48.f, Sipping))) * Saucer.GetRotation();
		At.Blend(Saucer, FTransform(Tipped, Near), Up);
	}
	else
	{
		AClubStage::HoldInHand(Who, Cup, Its.bInView, TeaLocal::GripHeight, T);
		At.Blend(Saucer, FTransform(Cup->GetComponentQuat(), Cup->GetComponentLocation()), Ramp(T, 0.06f, 0.26f) * (1.f - Ramp(T, 0.76f, 0.95f)));
	}
	Cup->SetWorldLocationAndRotation(At.GetLocation(), At.GetRotation());
	DressGlass(Cup, Its.Level, ColorOf(Glass));
	Cup->SetVisibility(true);
}

void ATableTea::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		SetActorTickEnabled(false);
		return;
	}
	if (!IsValid(Table) || !Table->Teas || Table->Teas->GetInstanceCount() < NumGlasses)
	{
		return; // the table lays itself first
	}
	const int32 Full = ADormCanteen::SipsOfTea(this);
	bool bMoves = false;
	for (int32 i = 0; i < NumGlasses; ++i)
	{
		FShown& Its = Shown[i];
		Its.SipAge += DeltaSeconds;
		const bool bSips = Its.SipAge < SipSeconds && Its.Who.IsValid() && ASeatedGameTable::SatOn(Its.Who.Get()) == Table;
		const bool bAway = Levels[i] == Away;
		const float Wanted = bAway ? Its.Level : FMath::Clamp(static_cast<float>(Levels[i]) / Full, 0.f, 1.f);
		if (Its.bGone && !bAway && !bSips && Its.SipAge > SipSeconds + 1.f)
		{
			Its.Level = Wanted; // somebody has put it back
		}
		else if (!bSips || Its.SipAge > SipSeconds * TeaLocal::Gulp)
		{
			Its.Level = FMath::FInterpConstantTo(Its.Level, Wanted, DeltaSeconds, 0.6f); // it goes down while he swallows
		}
		if (bSips)
		{
			PlaceCup(i);
			if (Its.Step == 0 && Its.SipAge > SipSeconds * TeaLocal::Gulp)
			{
				Its.Step = 1;
				PlayAt(ASeatedGameTable::OneOf(GulpSounds), Its.Who->GetPawnViewLocation(), 0.7f);
			}
			else if (Its.Step == 1 && Its.SipAge > SipSeconds * 0.94f)
			{
				Its.Step = 2;
				PlayAt(PutDownSound, Boxes[i]->GetComponentLocation(), 0.45f);
			}
		}
		else if (Cups[i])
		{
			Cups[i]->DestroyComponent();
			Cups[i] = nullptr;
		}
		Its.bGone = bAway || bSips;
		ShowOnTable(i, Its.Level, Its.bGone);
		bMoves |= bSips || Its.Level != Wanted;
	}
	if (!bMoves)
	{
		SetActorTickEnabled(false);
	}
}
