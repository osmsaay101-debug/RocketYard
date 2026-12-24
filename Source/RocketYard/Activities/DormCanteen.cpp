#include "Activities/DormCanteen.h"
#include "Activities/ClubStage.h"
#include "Activities/DormFixture.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_Stamina.h"
#include "Player/RYFirstPersonHands.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"

namespace CanteenLocal
{
	/** Every canteen of every world in this process: one per match */
	TArray<TWeakObjectPtr<ADormCanteen>> All;

	/** The window behind the counter, as built by Tools/Blender/build_dorm_canteen_g115.py (cm) */
	const FVector WindowMiddle(64.0, 0.0, 152.0);
	const FVector WindowHalf(30.0, 112.0, 50.0);
	/** Half as high as the products are */
	constexpr double HalfProduct = 6.5;

	/** Null when it is not there yet: leaves a gap, not an error at every start */
	template <typename T>
	T* Load(const TCHAR* Path)
	{
		return FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(FString(Path))) ? LoadObject<T>(nullptr, Path) : nullptr;
	}

	void Tell(const APawn* Who, const FString& Text, ENotifySeverity Severity = ENotifySeverity::Info)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}
}

const FVector ADormCanteen::Spot(10640.f, -17400.f, 441.f); // where the kitchen shack stood

ADormCanteen::ADormCanteen()
{
	bReplicates = true;
	bAlwaysRelevant = true; // what somebody holds is seen everywhere
	SetNetUpdateFrequency(10.f);
	PrimaryActorTick.bCanEverTick = true;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	auto Part = [this](const FName Name)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Root);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		return C;
	};
	Hut = Part(TEXT("Hut"));
	Hut->SetStaticMesh(CanteenLocal::Load<UStaticMesh>(TEXT("/Game/Art/DormIsland/Canteen/SM_DormCanteen.SM_DormCanteen")));
	Hut->SetCollisionProfileName(TEXT("BlockAll"));
	Hut->SetCanEverAffectNavigation(true);
	Stock = Part(TEXT("Stock"));
	Stock->SetStaticMesh(CanteenLocal::Load<UStaticMesh>(TEXT("/Game/Art/DormIsland/Canteen/SM_DormCanteen_Stock.SM_DormCanteen_Stock")));
	Stock->SetCastShadow(false);
	Stock->SetCullDistance(3500.f);
	for (int32 i = 0; i < MaxProducts; ++i)
	{
		Products.Add(Part(*FString::Printf(TEXT("Product_%d"), i)));
		Products[i]->SetCastShadow(false);
		Products[i]->SetCullDistance(3500.f);
	}

	Window = CreateDefaultSubobject<UBoxComponent>(TEXT("Window"));
	Window->SetupAttachment(Root);
	Window->SetRelativeLocation(CanteenLocal::WindowMiddle);
	Window->SetBoxExtent(CanteenLocal::WindowHalf);
	Window->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Window->SetCollisionResponseToAllChannels(ECR_Ignore);
	Window->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Window->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	Window->SetGenerateOverlapEvents(false);
	Window->SetCanEverAffectNavigation(false);
	Window->CanCharacterStepUpOn = ECB_No;

	Table = CanteenLocal::Load<UDataTable>(TEXT("/Game/Data/DT_Canteen.DT_Canteen"));
	MouthClip = CanteenLocal::Load<UAnimSequence>(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Drink.Anim_Prisoner_V3_Drink"));
	CoinSound = CanteenLocal::Load<USoundBase>(TEXT("/Game/Audio/Club/SFX_Club_CoinJingle.SFX_Club_CoinJingle"));
	OpenSound = CanteenLocal::Load<USoundBase>(TEXT("/Game/Audio/Club/SFX_Club_SodaOpen.SFX_Club_SodaOpen"));
	GulpSound = CanteenLocal::Load<USoundBase>(TEXT("/Game/Audio/Club/SFX_Club_Gulp_01.SFX_Club_Gulp_01"));
	PutDownSound = CanteenLocal::Load<USoundBase>(TEXT("/Game/Audio/Club/SFX_Club_GlassDown.SFX_Club_GlassDown"));
	CloseSounds = CanteenLocal::Load<USoundAttenuation>(TEXT("/Game/Audio/Club/ATT_Club_Close.ATT_Club_Close"));
}

void ADormCanteen::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ADormCanteen, InHand);
}

void ADormCanteen::BeginPlay()
{
	Super::BeginPlay();
	CanteenLocal::All.AddUnique(this);
	FillShelf();
}

void ADormCanteen::EndPlay(const EEndPlayReason::Type Reason)
{
	CanteenLocal::All.RemoveAll([this](const TWeakObjectPtr<ADormCanteen>& C) { return !C.IsValid() || C.Get() == this; });
	Super::EndPlay(Reason);
}

ADormCanteen* ADormCanteen::Get(const UObject* WorldContext)
{
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	for (const TWeakObjectPtr<ADormCanteen>& C : CanteenLocal::All)
	{
		if (C.IsValid() && C->GetWorld() == World)
		{
			return C.Get();
		}
	}
	return nullptr;
}

// =====================================================================================================================
// The shelf
// =====================================================================================================================

void ADormCanteen::FillShelf()
{
	Ids.Reset();
	if (Table && Table->GetRowStruct() == FRYCanteenRow::StaticStruct())
	{
		Ids = Table->GetRowNames();
	}
	ensureMsgf(Ids.Num() <= MaxProducts, TEXT("DT_Canteen has %d products, the shelf has room for %d"), Ids.Num(), MaxProducts);
	Ids.SetNum(FMath::Min(Ids.Num(), MaxProducts));
	Lifted.Init(0.f, MaxProducts);
	for (int32 i = 0; i < MaxProducts; ++i)
	{
		const FRYCanteenRow* Row = RowOf(i);
		Products[i]->SetStaticMesh(Row ? Row->Mesh.Get() : nullptr);
		Products[i]->SetRelativeLocation(Row ? Row->Place : FVector::ZeroVector);
		Products[i]->SetCustomPrimitiveDataFloat(1, 1.f); // M_Canteen_Lit: under the bulb of the hut, so it is seen at night too
	}
	Stock->SetCustomPrimitiveDataFloat(1, 1.f);
}

const FRYCanteenRow* ADormCanteen::RowOf(int32 Product) const
{
	return Table && Ids.IsValidIndex(Product) ? Table->FindRow<FRYCanteenRow>(Ids[Product], TEXT("Canteen"), false) : nullptr;
}

FVector ADormCanteen::MiddleOf(const FRYCanteenRow& Row) const
{
	return GetActorTransform().TransformPosition(Row.Place + FVector(0.0, 0.0, CanteenLocal::HalfProduct));
}

int32 ADormCanteen::ProductAt(const ACH_Prisoner* Prisoner) const
{
	FVector Eye, End;
	Prisoner->GetInteractionTrace(Eye, End);
	if (Prisoner->IsSeated() || FVector::DistSquared(Eye, Window->GetComponentLocation()) > FMath::Square(400.0))
	{
		return INDEX_NONE; // nearly always: he is somewhere else
	}
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(CanteenLook), false, Prisoner);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Eye, End, ECC_Visibility, Params) || Hit.GetComponent() != Window.Get())
	{
		return INDEX_NONE;
	}
	int32 Best = INDEX_NONE;
	float Nearest = PointRadius;
	for (int32 i = 0; i < Ids.Num(); ++i)
	{
		const FRYCanteenRow* Row = RowOf(i);
		const float Off = Row ? FMath::PointDistToLine(MiddleOf(*Row), End - Eye, Eye) : Nearest;
		if (Off < Nearest)
		{
			Nearest = Off;
			Best = i;
		}
	}
	return Best;
}

// =====================================================================================================================
// What is in the hands
// =====================================================================================================================

int32 ADormCanteen::TreatIndex(const ACH_Prisoner* Prisoner) const
{
	return InHand.IndexOfByPredicate([Prisoner](const FCanteenTreat& T) { return T.Who == Prisoner; });
}

const FCanteenTreat* ADormCanteen::TreatOf(const ACH_Prisoner* Prisoner)
{
	const ADormCanteen* Canteen = Prisoner ? Get(Prisoner) : nullptr;
	const int32 Mine = Canteen ? Canteen->TreatIndex(Prisoner) : INDEX_NONE;
	return Mine != INDEX_NONE ? &Canteen->InHand[Mine] : nullptr;
}

bool ADormCanteen::HoldsPaper(const ACH_Prisoner* Prisoner)
{
	const FCanteenTreat* Mine = TreatOf(Prisoner);
	const FRYCanteenRow* Row = Mine ? Get(Prisoner)->RowOf(Mine->Product) : nullptr;
	return Row && Row->Kind == ECanteenKind::Paper;
}

bool ADormCanteen::TakePaper(ACH_Prisoner* Prisoner)
{
	if (!HoldsPaper(Prisoner) || !Prisoner->HasAuthority())
	{
		return false;
	}
	ADormCanteen* Canteen = Get(Prisoner);
	Canteen->InHand.RemoveAt(Canteen->TreatIndex(Prisoner));
	Canteen->ForceNetUpdate();
	return true;
}

bool ADormCanteen::CanHold(const ACH_Prisoner* Prisoner)
{
	const URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	return IsValid(Prisoner) && !Prisoner->IsTased() && !Prisoner->IsGettingUp() && !Prisoner->IsHandsUp() && !Prisoner->IsAdminSpectating() && !Prisoner->GetCarriedActor()
		&& !Prisoner->GetHeldFloppingFish() && !(Tactile && Tactile->GetActiveStation())
		&& (!Prisoner->IsSeated() || ADormFixture::SatOn(Prisoner) || AClubStage::SatOn(Prisoner));
}

bool ADormCanteen::HasFullHand(const ACH_Prisoner* Prisoner)
{
	if (TreatOf(Prisoner) || AClubStage::DrinkOf(Prisoner))
	{
		CanteenLocal::Tell(Prisoner, TEXT("Once elindekini bitir."));
		return true;
	}
	return false;
}

// =====================================================================================================================
// Server
// =====================================================================================================================

bool ADormCanteen::TakeTurn(ACH_Prisoner* Prisoner, float Seconds)
{
	const double Now = GetWorld()->GetTimeSeconds();
	double& Next = NextTurn.FindOrAdd(Prisoner, 0.0);
	if (Now < Next)
	{
		return false;
	}
	Next = Now + Seconds;
	return true;
}

void ADormCanteen::Give(ACH_Prisoner* Prisoner, uint8 Product, uint8 Uses)
{
	if (Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	FCanteenTreat& New = InHand.AddDefaulted_GetRef();
	New.Who = Prisoner;
	New.Product = Product;
	New.UsesLeft = Uses;
	ForceNetUpdate();
}

void ADormCanteen::ServerBuy(ACH_Prisoner* Prisoner, int32 Product)
{
	// Who: the caller's own body, standing, his hands free. How far: BuyRange from the body the server has for him to that product;
	// the client only says which. How often: BuyCooldown.
	const FRYCanteenRow* Row = RowOf(Product);
	if (!HasAuthority() || !Row || !IsValid(Prisoner) || Prisoner->IsSeated() || FVector::Dist(Prisoner->GetActorLocation(), MiddleOf(*Row)) > BuyRange
		|| !TakeTurn(Prisoner, BuyCooldown) || HasFullHand(Prisoner))
	{
		return;
	}
	if (!CanHold(Prisoner))
	{
		CanteenLocal::Tell(Prisoner, TEXT("Once ellerini bosalt."));
		return;
	}
	if (!Prisoner->GetStashComponent()->SpendPersonalCoins(Row->Price))
	{
		CanteenLocal::Tell(Prisoner, FString::Printf(TEXT("Paran yetmiyor, $%d lazim."), Row->Price), ENotifySeverity::Warning);
		return;
	}
	Give(Prisoner, static_cast<uint8>(Product), static_cast<uint8>(FMath::Clamp(Row->Uses, 1, 20)));
	Prisoner->GetInteractionComponent()->Multicast_PlayReachAnim(ERYHandGesture::Grab, false);
	Multicast_Fx(Prisoner, ECanteenFx::Buy, static_cast<uint8>(Product));
}

void ADormCanteen::ServerUse(ACH_Prisoner* Prisoner)
{
	// Who, how far: only what is in his own hand. How often: one sip or puff per UseSeconds.
	const int32 Mine = TreatIndex(Prisoner);
	const FRYCanteenRow* Row = Mine != INDEX_NONE ? RowOf(InHand[Mine].Product) : nullptr;
	if (!HasAuthority() || !Row || Row->Kind == ECanteenKind::Paper || InHand[Mine].UsesLeft == 0 || !CanHold(Prisoner) || !TakeTurn(Prisoner, UseSeconds * 0.9f))
	{
		return;
	}
	--InHand[Mine].UsesLeft;
	Prisoner->GetStaminaComponent()->AddStamina(Row->Energy / FMath::Max(1, Row->Uses));
	if (InHand[Mine].UsesLeft == 0 && Row->BoostSeconds > 0.f)
	{
		Prisoner->GetStaminaComponent()->StartBoost(Row->BoostSeconds);
		CanteenLocal::Tell(Prisoner, FString::Printf(TEXT("%.0f saniye daha hizlisin!"), Row->BoostSeconds), ENotifySeverity::Success);
	}
	Multicast_Fx(Prisoner, ECanteenFx::Use, InHand[Mine].Product);
	ForceNetUpdate();
}

bool ADormCanteen::ServerDrop(ACH_Prisoner* Prisoner)
{
	// Who, how far, how often: UCOMP_PrisonerCarry::Server_DropHeld; only what is in his own hand, onto the ground before him
	const int32 Mine = TreatIndex(Prisoner);
	FVector Ground;
	if (!HasAuthority() || Mine == INDEX_NONE || InHand[Mine].UsesLeft == 0 || !UCOMP_PrisonerCarry::FindGroundBefore(*Prisoner, 55.f, nullptr, Ground))
	{
		return false;
	}
	const FTransform At(FRotator(0.f, Prisoner->GetActorRotation().Yaw, 0.f), Ground);
	ACanteenItem* Item = GetWorld()->SpawnActorDeferred<ACanteenItem>(ACanteenItem::StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Item)
	{
		return false;
	}
	// Out of his hand before anybody can take it from the ground
	Item->Canteen = this;
	Item->Product = InHand[Mine].Product;
	Item->UsesLeft = InHand[Mine].UsesLeft;
	InHand.RemoveAt(Mine);
	Item->FinishSpawning(At);
	Multicast_Fx(Prisoner, ECanteenFx::PutDown, Item->Product);
	ForceNetUpdate();
	return true;
}

void ADormCanteen::ServerTake(ACH_Prisoner* Prisoner, ACanteenItem* Item)
{
	// Who: the caller's own body, his hands free. How far: BuyRange from the body the server has for him. How often: BuyCooldown, and it
	// is gone from the ground then.
	if (!HasAuthority() || !IsValid(Item) || Item->Canteen != this || !CanHold(Prisoner) || FVector::Dist(Prisoner->GetActorLocation(), Item->GetActorLocation()) > BuyRange
		|| !TakeTurn(Prisoner, BuyCooldown) || HasFullHand(Prisoner))
	{
		return;
	}
	const uint8 Product = Item->Product, Uses = Item->UsesLeft;
	Item->Destroy();
	Give(Prisoner, Product, Uses);
}

void ADormCanteen::ServerWatch()
{
	const double Now = GetWorld()->GetTimeSeconds();
	for (int32 i = InHand.Num() - 1; i >= 0; --i)
	{
		ACH_Prisoner* Who = InHand[i].Who;
		const bool bGone = !IsValid(Who) || (InHand[i].UsesLeft == 0 && Now >= NextTurn.FindRef(Who));
		if (!bGone && CanHold(Who) && Who->GetEquippedToolSlot() == 0)
		{
			continue;
		}
		// Used up; or something else is in his hands, or he was knocked down: it was paid for, so it falls to the ground
		if (bGone || !ServerDrop(Who))
		{
			InHand.RemoveAt(i);
			ForceNetUpdate();
		}
	}
	for (auto It = NextTurn.CreateIterator(); It; ++It)
	{
		if (!It->Key.IsValid() || Now > It->Value + 5.0)
		{
			It.RemoveCurrent();
		}
	}
}

void ADormCanteen::Interact_Implementation(AController* Interactor)
{
	// A player's key says what he points at (HandleUseKey); this is for a use the server starts by itself
	ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (HasAuthority() && Prisoner)
	{
		ServerBuy(Prisoner, ProductAt(Prisoner));
	}
}

// =====================================================================================================================
// The player's own machine
// =====================================================================================================================

bool ADormCanteen::HandleUseKey(ACH_Prisoner* Prisoner)
{
	const ADormCanteen* Canteen = Get(Prisoner);
	const int32 Product = Canteen ? Canteen->ProductAt(Prisoner) : INDEX_NONE;
	if (Product == INDEX_NONE)
	{
		return false;
	}
	if (URYFirstPersonHands* Hands = Prisoner->GetFirstPersonHands())
	{
		Hands->PlayGesture(ERYHandGesture::Grab, Canteen->Products[Product]->GetComponentLocation());
	}
	Prisoner->GetInteractionComponent()->Server_CanteenBuy(static_cast<uint8>(Product));
	return true;
}

bool ADormCanteen::HandleClick(ACH_Prisoner* Prisoner)
{
	const FCanteenTreat* Mine = TreatOf(Prisoner);
	if (!Mine)
	{
		return false;
	}
	ADormCanteen* Canteen = Get(Prisoner);
	FHeld* Shown = Canteen->HeldBy(Prisoner);
	if (Mine->UsesLeft > 0 && !HoldsPaper(Prisoner) && CanHold(Prisoner) && Shown && Shown->UseAge >= Canteen->UseSeconds)
	{
		Shown->UseAge = 0.f; // at once on his own screen
		Prisoner->GetInteractionComponent()->Server_CanteenUse();
	}
	return true;
}

FText ADormCanteen::HandsPrompt(const ACH_Prisoner* Prisoner)
{
	const FCanteenTreat* Mine = TreatOf(Prisoner);
	const FRYCanteenRow* Row = Mine ? Get(Prisoner)->RowOf(Mine->Product) : nullptr;
	if (!Row || Mine->UsesLeft == 0 || !CanHold(Prisoner))
	{
		return FText::GetEmpty();
	}
	const FString Name = Row->DisplayName.ToString();
	return FText::FromString(Row->Kind == ECanteenKind::Paper ? Name + TEXT(": biten rulonun yerine tak")
		: FString::Printf(TEXT("[Sol Tik] %s %s (%d/%d)"), *Name, Row->Kind == ECanteenKind::Cigarette ? TEXT("Tuttur") : TEXT("Ic"), static_cast<int32>(Mine->UsesLeft), Row->Uses));
}

FText ADormCanteen::GetInteractPrompt_Implementation() const
{
	const FRYCanteenRow* Row = RowOf(LookedAt);
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!Row || !Prisoner || TreatOf(Prisoner))
	{
		return FText::GetEmpty();
	}
	const FString Name = Row->DisplayName.ToString();
	return Prisoner->GetStashComponent()->PersonalBlackMarketCoins < Row->Price ? FText::FromString(FString::Printf(TEXT("%s: $%d lazim"), *Name, Row->Price))
		: RYUseKeys::Line(ERYUse::Use, FString::Printf(TEXT("%s Al ($%d)"), *Name, Row->Price));
}

// =====================================================================================================================
// Looks and sounds
// =====================================================================================================================

void ADormCanteen::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority())
	{
		WatchClock += DeltaSeconds;
		if (WatchClock >= 0.25f)
		{
			WatchClock = 0.f;
			ServerWatch();
		}
	}
	if (URYTactileFX::ShowsCosmetics(this))
	{
		UpdateShelf(DeltaSeconds);
		UpdateHeld(DeltaSeconds);
	}
}

void ADormCanteen::UpdateShelf(float DeltaSeconds)
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const ACH_Prisoner* Mine = PC && PC->IsLocalController() ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	LookedAt = Mine ? ProductAt(Mine) : INDEX_NONE;
	for (int32 i = 0; i < Ids.Num(); ++i)
	{
		const float Wanted = i == LookedAt && !TreatOf(Mine) ? 1.f : 0.f;
		const FRYCanteenRow* Row = Lifted[i] != Wanted ? RowOf(i) : nullptr;
		if (Row)
		{
			Lifted[i] = FMath::FInterpConstantTo(Lifted[i], Wanted, DeltaSeconds, 7.f);
			Products[i]->SetRelativeLocation(Row->Place + Lift * FMath::SmoothStep(0.f, 1.f, Lifted[i]));
			Products[i]->SetCustomPrimitiveDataFloat(0, Lifted[i]); // the bright rim in M_Canteen_Lit
		}
	}
}

void ADormCanteen::PlayAt(USoundBase* Sound, const FVector& At, float Volume) const
{
	if (Sound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, At, FRotator::ZeroRotator, Volume, FMath::FRandRange(0.94f, 1.06f), 0.f, CloseSounds);
	}
}

void ADormCanteen::BlowSmoke(const ACH_Prisoner& Who) const
{
	FVector Eye, End;
	Who.GetInteractionTrace(Eye, End);
	const FVector Aim = (End - Eye).GetSafeNormal();
	const bool bOwnView = Who.IsLocallyControlled() && !Who.IsThirdPerson();
	FRYBurstParams Smoke = FRYBurstParams::Smoke(FLinearColor(0.62f, 0.62f, 0.66f), 7);
	Smoke.Speed = 60.f;
	Smoke.ConeDegrees = 14.f;
	Smoke.Gravity = -28.f;
	Smoke.SizeCm = 2.2f;
	Smoke.EndSizeScale = 4.f;
	Smoke.Life = 1.5f;
	URYTactileFX::Burst(this, Eye + Aim * (bOwnView ? 34.0 : 18.0) - FVector(0.0, 0.0, 9.0), Aim, Smoke);
}

void ADormCanteen::Multicast_Fx_Implementation(ACH_Prisoner* Who, ECanteenFx Fx, uint8 Product)
{
	const FRYCanteenRow* Row = RowOf(Product);
	if (!URYTactileFX::ShowsCosmetics(this) || !IsValid(Who) || !Row)
	{
		return;
	}
	const bool bDrink = Row->Kind == ECanteenKind::Drink;
	const FVector Chest = Who->GetPawnViewLocation() - FVector(0.0, 0.0, 30.0);
	switch (Fx)
	{
	case ECanteenFx::Buy:
		PlayAt(CoinSound, Chest, 0.7f);
		if (bDrink)
		{
			PlayAt(OpenSound, Chest);
		}
		break;
	case ECanteenFx::Use:
	{
		if (FHeld* Mine = HeldBy(Who); Mine && !(Who->IsLocallyControlled() && Mine->UseAge < UseSeconds * 0.6f))
		{
			Mine->UseAge = 0.f;
		}
		Who->PlayOneShot(MouthClip);
		// The swallow while it is at the mouth, the smoke when the hand is down again
		const TWeakObjectPtr<ACH_Prisoner> Weak(Who);
		FTimerHandle Timer;
		GetWorldTimerManager().SetTimer(Timer, FTimerDelegate::CreateWeakLambda(this, [this, Weak, bDrink]()
		{
			const ACH_Prisoner* Still = Weak.Get();
			if (Still && bDrink)
			{
				PlayAt(GulpSound, Still->GetPawnViewLocation(), 0.8f);
			}
			else if (Still)
			{
				BlowSmoke(*Still);
				URYTactileFX::Sound(this, nullptr, ERYProcSfx::Hiss, Still->GetPawnViewLocation(), 0.12f, 0.6f);
			}
		}), UseSeconds * (bDrink ? 0.45f : 0.85f), false);
		break;
	}
	case ECanteenFx::PutDown:
		PlayAt(PutDownSound, Chest, 0.6f);
		break;
	}
}

ADormCanteen::FHeld* ADormCanteen::HeldBy(const ACH_Prisoner* Who)
{
	return Held.FindByPredicate([Who](const FHeld& H) { return H.Who.Get() == Who; });
}

void ADormCanteen::UpdateHeld(float DeltaSeconds)
{
	for (int32 i = Held.Num() - 1; i >= 0; --i)
	{
		const ACH_Prisoner* Who = Held[i].Who.Get();
		const int32 Still = Who ? TreatIndex(Who) : INDEX_NONE;
		if (Still == INDEX_NONE || InHand[Still].Product != Held[i].Product || !Held[i].Thing.IsValid())
		{
			if (Held[i].Thing.IsValid())
			{
				Held[i].Thing->DestroyComponent();
			}
			Held.RemoveAtSwap(i);
		}
	}
	for (const FCanteenTreat& T : InHand)
	{
		ACH_Prisoner* Who = T.Who;
		const FRYCanteenRow* Row = RowOf(T.Product);
		if (!IsValid(Who) || !Row || !Who->GetMesh())
		{
			continue;
		}
		FHeld* H = HeldBy(Who);
		if (!H)
		{
			H = &Held.AddDefaulted_GetRef();
			H->Who = Who;
			H->Product = T.Product;
			H->bInView = !(Who->IsLocallyControlled() && !Who->IsThirdPerson()); // HoldInHand hangs it up
			UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
			C->SetStaticMesh(Row->HandMesh ? Row->HandMesh : Row->Mesh);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCastShadow(false);
			C->SetUsingAbsoluteScale(true);
			C->RegisterComponent();
			H->Thing = C;
		}
		H->UseAge += DeltaSeconds;
		const bool bCigarette = Row->Kind == ECanteenKind::Cigarette;
		if (bCigarette)
		{
			H->Thing->SetRelativeScale3D(FVector(1.0, 1.0, FMath::Lerp(0.55, 1.0, static_cast<double>(T.UsesLeft) / FMath::Max(1, Row->Uses)))); // burns down
		}
		AClubStage::HoldInHand(Who, H->Thing.Get(), H->bInView, Row->GripHeight, H->UseAge / FMath::Max(0.1f, UseSeconds), bCigarette);
	}
}

// =====================================================================================================================
// Put down
// =====================================================================================================================

ACanteenItem::ACanteenItem()
{
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetUpdateFrequency(2.f);
	InitialLifeSpan = 600.f; // nobody sweeps the yard
	PrimaryActorTick.bCanEverTick = true; // until its look is known
	PrimaryActorTick.TickInterval = 0.05f;

	Bottom = CreateDefaultSubobject<USceneComponent>(TEXT("Bottom"));
	SetRootComponent(Bottom);
	Box = CreateDefaultSubobject<UBoxComponent>(TEXT("Box"));
	Box->SetupAttachment(Bottom);
	Box->SetRelativeLocation(FVector(0.0, 0.0, 9.0));
	Box->SetBoxExtent(FVector(9.0, 9.0, 9.0));
	Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Box->SetCollisionResponseToAllChannels(ECR_Ignore);
	Box->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Box->SetCanEverAffectNavigation(false);
	Thing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Thing"));
	Thing->SetupAttachment(Bottom);
	Thing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Thing->SetCanEverAffectNavigation(false);
	Thing->SetCullDistance(3500.f);
}

void ACanteenItem::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACanteenItem, Canteen);
	DOREPLIFETIME(ACanteenItem, Product);
	DOREPLIFETIME(ACanteenItem, UsesLeft);
}

void ACanteenItem::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	// A guest may get it before the canteen
	if (const FRYCanteenRow* Row = IsValid(Canteen) ? Canteen->RowOf(Product) : nullptr)
	{
		Thing->SetStaticMesh(Row->HandMesh ? Row->HandMesh : Row->Mesh);
		if (Row->Kind == ECanteenKind::Cigarette)
		{
			Thing->SetRelativeLocationAndRotation(FVector(-4.0, 0.0, 0.7), FRotator(-90.f, 0.f, 0.f)); // lies there
		}
		SetActorTickEnabled(false);
	}
}

void ACanteenItem::Interact_Implementation(AController* Interactor)
{
	// Who, how far, how often: ADormCanteen::ServerTake
	ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (HasAuthority() && Prisoner && IsValid(Canteen))
	{
		Canteen->ServerTake(Prisoner, this); // can destroy this
	}
}

FText ACanteenItem::GetInteractPrompt_Implementation() const
{
	const FRYCanteenRow* Row = IsValid(Canteen) ? Canteen->RowOf(Product) : nullptr;
	return Row ? RYUseKeys::Line(ERYUse::Take, Row->DisplayName.ToString() + TEXT(" Al")) : FText::GetEmpty();
}
