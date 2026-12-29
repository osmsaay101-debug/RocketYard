#include "Activities/DormCanteen.h"
#include "Activities/ClubStage.h"
#include "Activities/DormFixture.h"
#include "Activities/TableTea.h"
#include "Animation/ABP_ClubPerformer.h"
#include "Animation/AnimSequence.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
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
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"

namespace CanteenLocal
{
	/** Every canteen of every world in this process: one per match */
	TArray<TWeakObjectPtr<ADormCanteen>> All;

	/** The opening over the counter with everything that is for sale, as built by Tools/Blender/build_dorm_canteen_g125.py (cm) */
	const FVector WindowMiddle(66.0, 0.0, 155.0);
	const FVector WindowHalf(30.0, 123.0, 50.0);
	/** The upper edge of the shutter when it is down, and how far it goes up */
	const FVector ShutterPlace(56.0, 0.0, 206.0);
	constexpr float ShutterWay = 96.f;
	const FVector ChainPlace(42.0, 104.0, 206.0);
	/** Where the keeper stands: at the counter, at the chain */
	const FVector AtCounter(4.0, 3.25, 12.0); // his middle is that far beside the origin of the mesh
	const FVector AtChainSpot(8.0, 91.25, 12.0);
	const FName HandBone(TEXT("RightHand"));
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

	/** G-174: a sip of tea as AClubStage::HoldInHand knows it, only that the glass tips half as far as a can */
	float TeaSip(float T)
	{
		return T < 0.28f ? T * (0.145f / 0.28f) : T < 0.68f ? 0.145f : T < 1.f ? 0.835f + (T - 0.68f) * (0.165f / 0.32f) : T;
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
	Hut->SetStaticMesh(CanteenLocal::Load<UStaticMesh>(TEXT("/Game/Art/DormIsland/Canteen/SM_Kantin_Hut.SM_Kantin_Hut")));
	Hut->SetCollisionProfileName(TEXT("BlockAll"));
	Hut->SetCanEverAffectNavigation(true);
	Stock = Part(TEXT("Stock"));
	Stock->SetStaticMesh(CanteenLocal::Load<UStaticMesh>(TEXT("/Game/Art/DormIsland/Canteen/SM_Kantin_Goods.SM_Kantin_Goods")));
	Stock->SetCastShadow(false);
	Stock->SetCullDistance(3500.f);
	Shutter = Part(TEXT("Shutter"));
	Shutter->SetStaticMesh(CanteenLocal::Load<UStaticMesh>(TEXT("/Game/Art/DormIsland/Canteen/SM_Kantin_Shutter.SM_Kantin_Shutter")));
	Chain = Part(TEXT("Chain"));
	Chain->SetStaticMesh(CanteenLocal::Load<UStaticMesh>(TEXT("/Game/Art/DormIsland/Canteen/SM_Kantin_Chain.SM_Kantin_Chain")));
	Chain->SetRelativeLocation(CanteenLocal::ChainPlace);
	Chain->SetCastShadow(false);
	Chain->SetCullDistance(2500.f);

	Keeper = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Keeper"));
	Keeper->SetupAttachment(Root);
	Keeper->SetRelativeLocationAndRotation(CanteenLocal::AtCounter, FRotator(0.f, -90.f, 0.f)); // the bodies look along +Y
	Keeper->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Keeper->SetCanEverAffectNavigation(false);
	Keeper->SetSkeletalMesh(CanteenLocal::Load<USkeletalMesh>(TEXT("/Game/Art/Characters/Avatar/SK_Av_Body.SK_Av_Body"))); // G-161: dressed in BeginPlay
	Keeper->SetAnimInstanceClass(UABP_ClubPerformer::StaticClass());
	Keeper->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	Keeper->bEnableUpdateRateOptimizations = true;
	Keeper->SetCullDistance(6000.f);
	Served = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Served"));
	Served->SetupAttachment(Keeper, TEXT("Serve")); // sockets of SK_Av_Body
	KeeperRag = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("KeeperRag"));
	KeeperRag->SetupAttachment(Keeper, TEXT("Rag"));
	KeeperRag->SetStaticMesh(CanteenLocal::Load<UStaticMesh>(TEXT("/Game/Art/Characters/G50/SM_Trader_Canteen_Rag.SM_Trader_Canteen_Rag")));
	for (UStaticMeshComponent* C : { Served.Get(), KeeperRag.Get() })
	{
		C->SetUsingAbsoluteScale(true); // the bones have a scale of 100
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetCastShadow(false);
		C->SetVisibility(false);
		C->SetCullDistance(2500.f);
	}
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
	#define RY_KEEPER_CLIP(Name) CanteenLocal::Load<UAnimSequence>(TEXT("/Game/Art/Characters/G50/Anim_Trader_Canteen_" Name ".Anim_Trader_Canteen_" Name))
	KeeperIdle = RY_KEEPER_CLIP("Idle");
	KeeperWipe = RY_KEEPER_CLIP("Wipe");
	KeeperServe = RY_KEEPER_CLIP("Serve");
	KeeperGreet = RY_KEEPER_CLIP("Greet");
	KeeperShrug = RY_KEEPER_CLIP("Shrug");
	KeeperChain = RY_KEEPER_CLIP("Chain");
	#undef RY_KEEPER_CLIP
	KeeperWalk = CanteenLocal::Load<UAnimSequence>(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Walk.Anim_Prisoner_V3_Walk"));
	#define RY_CANTEEN_SOUND(Name) CanteenLocal::Load<USoundBase>(TEXT("/Game/Audio/Canteen/" Name "." Name))
	ShutterLoop = RY_CANTEEN_SOUND("SFX_Shutter_Run");
	ShutterStopSound = RY_CANTEEN_SOUND("SFX_Shutter_Stop");
	ShutterLockSound = RY_CANTEEN_SOUND("SFX_Shutter_Lock");
	KeeperYesSounds = { RY_CANTEEN_SOUND("SFX_Keeper_Mm_01"), RY_CANTEEN_SOUND("SFX_Keeper_Mm_02") };
	KeeperNoSound = RY_CANTEEN_SOUND("SFX_Keeper_No");
	#undef RY_CANTEEN_SOUND
	ShutterFar = CanteenLocal::Load<USoundAttenuation>(TEXT("/Game/Audio/Canteen/ATT_Canteen_Shutter.ATT_Canteen_Shutter"));
	CoinSound = CanteenLocal::Load<USoundBase>(TEXT("/Game/Audio/Club/SFX_Club_CoinJingle.SFX_Club_CoinJingle"));
	PourSound = CanteenLocal::Load<USoundBase>(TEXT("/Game/Audio/Club/SFX_Club_Pour.SFX_Club_Pour"));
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
	UCOMP_Avatar::Dress(Keeper, TEXT("Trader_Canteen"), true);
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
	PutShutter();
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
	// G-182: the jars stand before the shutter: whoever has a glass fills it at night too
	const FCanteenTreat* Glass = HoldsGlass(Prisoner) ? TreatOf(Prisoner) : nullptr;
	const bool bOpen = ShutterUp >= 0.85f;
	FVector Eye, End;
	Prisoner->GetInteractionTrace(Eye, End);
	if ((!bOpen && !Glass) || Prisoner->IsSeated() || FVector::DistSquared(Eye, Window->GetComponentLocation()) > FMath::Square(400.0))
	{
		return INDEX_NONE; // nearly always: he is somewhere else
	}
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(CanteenLook), false, Prisoner);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Eye, End, ECC_Visibility, Params) || (Glass ? Hit.GetActor() != this : Hit.GetComponent() != Window.Get()))
	{
		return INDEX_NONE;
	}
	int32 Best[2] = { INDEX_NONE, INDEX_NONE }; // for sale; for his glass
	float Nearest[2] = { bOpen ? PointRadius : 0.f, Glass ? TNumericLimits<float>::Max() : JarRadius };
	for (int32 i = 0; i < Ids.Num(); ++i)
	{
		const FRYCanteenRow* Row = RowOf(i);
		const int32 Of = Row && Row->Kind == ECanteenKind::Tea ? 1 : 0;
		const float Off = Row ? FMath::PointDistToLine(MiddleOf(*Row), End - Eye, Eye) : Nearest[Of];
		if (Off < Nearest[Of])
		{
			Nearest[Of] = Off;
			Best[Of] = i;
		}
	}
	const bool bJar = Best[1] != INDEX_NONE && Nearest[1] < Nearest[0];
	if (!Glass)
	{
		return bJar ? Best[1] : Best[0];
	}
	// G-182: who brings an empty glass gets it filled wherever he looks, nothing else is in the way. With a full one he can buy a pack: it goes into his pocket
	const FRYCanteenRow* Pack = RowOf(Best[0]);
	return Best[1] != INDEX_NONE && Glass->UsesLeft < SipsOfTea(this) ? Best[1] : !bJar && Pack && Pack->Kind == ECanteenKind::Cigarette ? Best[0] : Best[1];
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

int32 ADormCanteen::FirstDrink(const UObject* WorldContext)
{
	for (int32 i = 0; i < MaxProducts; ++i)
	{
		if (DrinkRow(WorldContext, i))
		{
			return i;
		}
	}
	return INDEX_NONE;
}

const FRYCanteenRow* ADormCanteen::DrinkRow(const UObject* WorldContext, int32 Drink)
{
	// The tables may be there before the canteen is: then the table of the game says it
	const ADormCanteen* Canteen = Get(WorldContext);
	const UDataTable* Rows = (Canteen ? Canteen : GetDefault<ADormCanteen>())->Table;
	int32 i = 0;
	if (Rows && Rows->GetRowStruct() == FRYCanteenRow::StaticStruct())
	{
		for (const TPair<FName, uint8*>& Each : Rows->GetRowMap()) // in the order of Ids
		{
			if (i++ == Drink)
			{
				const FRYCanteenRow* Row = reinterpret_cast<const FRYCanteenRow*>(Each.Value);
				return Row->Kind == ECanteenKind::Tea ? Row : nullptr;
			}
		}
	}
	return nullptr;
}

bool ADormCanteen::CanFill(const FCanteenTreat& Glass, int32 Product) const
{
	const FRYCanteenRow* Row = RowOf(Product);
	return Row && (Glass.Product != Product || Glass.UsesLeft < Row->Uses);
}

bool ADormCanteen::IsTea(int32 Product) const
{
	const FRYCanteenRow* Row = RowOf(Product);
	return Row && Row->Kind == ECanteenKind::Tea;
}

bool ADormCanteen::HoldsGlass(const ACH_Prisoner* Prisoner)
{
	const FCanteenTreat* Mine = TreatOf(Prisoner);
	return Mine && Get(Prisoner)->IsTea(Mine->Product);
}

int32 ADormCanteen::SipsOfTea(const UObject* WorldContext)
{
	const FRYCanteenRow* Row = DrinkRow(WorldContext, FirstDrink(WorldContext));
	return Row ? FMath::Clamp(Row->Uses, 1, 20) : 5;
}

bool ADormCanteen::ServerGiveGlass(ACH_Prisoner* Prisoner, uint8 Sips, int32 Drink)
{
	const int32 Tea = IsTea(Drink) ? Drink : FirstDrink(this);
	if (!HasAuthority() || Tea == INDEX_NONE || !CanHold(Prisoner) || HasFullHand(Prisoner))
	{
		return false;
	}
	Give(Prisoner, static_cast<uint8>(Tea), Sips);
	return true;
}

int32 ADormCanteen::ServerTakeGlass(ACH_Prisoner* Prisoner, uint8* OutDrink)
{
	const int32 Mine = HasAuthority() && HoldsGlass(Prisoner) ? TreatIndex(Prisoner) : INDEX_NONE;
	if (Mine == INDEX_NONE)
	{
		return INDEX_NONE;
	}
	const int32 Sips = InHand[Mine].UsesLeft;
	if (OutDrink)
	{
		*OutDrink = InHand[Mine].Product;
	}
	InHand.RemoveAt(Mine);
	ForceNetUpdate();
	return Sips;
}

int32 ADormCanteen::NumGlasses() const
{
	int32 Count = 0;
	for (const FCanteenTreat& T : InHand)
	{
		Count += IsTea(T.Product) ? 1 : 0;
	}
	for (TActorIterator<ACanteenItem> It(GetWorld()); It; ++It)
	{
		Count += It->Canteen == this && IsTea(It->Product) ? 1 : 0;
	}
	return Count;
}

bool ADormCanteen::CanHold(const ACH_Prisoner* Prisoner)
{
	const URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	return IsValid(Prisoner) && !Prisoner->IsTased() && !Prisoner->IsGettingUp() && !Prisoner->IsHandsUp() && !Prisoner->IsAdminSpectating() && !Prisoner->GetCarriedActor()
		&& !Prisoner->GetHeldFloppingFish() && !(Tactile && Tactile->GetActiveStation())
		&& (!Prisoner->IsSeated() || ADormFixture::SatOn(Prisoner) || AClubStage::SatOn(Prisoner));
}

bool ADormCanteen::CanPoint(const ACH_Prisoner* Prisoner)
{
	return CanHold(Prisoner) && !Prisoner->IsSeated() && Prisoner->GetEquippedToolSlot() == 0 && !TreatOf(Prisoner) && !AClubStage::DrinkOf(Prisoner) && !UCOMP_Smoking::Smokes(Prisoner);
}

bool ADormCanteen::HasFullHand(const ACH_Prisoner* Prisoner)
{
	if (TreatOf(Prisoner) || AClubStage::DrinkOf(Prisoner) || UCOMP_Smoking::Smokes(Prisoner))
	{
		CanteenLocal::Tell(Prisoner, TEXT("Önce elindekini bitir."));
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
	// Who: the caller's own body, standing, his hands free unless it goes into the pocket. How far: BuyRange from the body the server
	// has for him to that product; the client only says which. How often: BuyCooldown, and only by day.
	const FRYCanteenRow* Row = RowOf(Product);
	const FVector There = !Row || Row->Kind == ECanteenKind::Tea ? Window->GetComponentLocation() : MiddleOf(*Row); // the keeper fills it, whichever jar it is
	if (!HasAuthority() || !Row || !IsValid(Prisoner) || Prisoner->IsSeated() || Prisoner->IsTased() || Prisoner->IsHandsUp()
		|| FVector::Dist(Prisoner->GetActorLocation(), There) > BuyRange || !TakeTurn(Prisoner, BuyCooldown))
	{
		return;
	}
	if (Row->Kind == ECanteenKind::Tea)
	{
		ServerFill(Prisoner, Product); // G-182: at night too, he helps himself then
		return;
	}
	if (!IsOpenNow())
	{
		CanteenLocal::Tell(Prisoner, TEXT("Kantin kapandı, sabah açılır."));
		return;
	}
	const bool bPack = Row->Kind == ECanteenKind::Cigarette;
	UCOMP_Smoking* Pocket = Prisoner->GetSmokingComponent();
	if (bPack && !Pocket->HasRoomFor(Ids[Product], Row->Uses))
	{
		CanteenLocal::Tell(Prisoner, TEXT("Cebinde bu markadan daha fazlasına yer yok."));
		return;
	}
	if (!bPack && HasFullHand(Prisoner))
	{
		return;
	}
	if (!bPack && !CanHold(Prisoner))
	{
		CanteenLocal::Tell(Prisoner, TEXT("Önce ellerini boşalt."));
		return;
	}
	if (!Prisoner->GetStashComponent()->SpendPersonalCoins(Row->Price))
	{
		CanteenLocal::Tell(Prisoner, FString::Printf(TEXT("Paran yetmiyor, $%d lazım."), Row->Price), ENotifySeverity::Warning);
		Multicast_Fx(Prisoner, ECanteenFx::NoMoney, static_cast<uint8>(Product));
		return;
	}
	if (bPack)
	{
		const bool bFirst = Pocket->GetPacks().Num() == 0;
		Pocket->ServerAdd(Ids[Product], Row->Uses);
		CanteenLocal::Tell(Prisoner, bFirst ? FString(TEXT("Paket cebinde. [7] ile bir tane çıkar, [SOL TIK] ile yak."))
			: FString::Printf(TEXT("Paket cebinde: %d sigaran var."), Pocket->CountInPocket()), ENotifySeverity::Success);
	}
	else
	{
		Give(Prisoner, static_cast<uint8>(Product), static_cast<uint8>(FMath::Clamp(Row->Uses, 1, 20)));
	}
	Prisoner->GetInteractionComponent()->Multicast_PlayReachAnim(ERYHandGesture::Grab, false);
	Multicast_Fx(Prisoner, ECanteenFx::Buy, static_cast<uint8>(Product));
}

void ADormCanteen::ServerFill(ACH_Prisoner* Prisoner, int32 Product)
{
	const int32 Mine = HoldsGlass(Prisoner) ? TreatIndex(Prisoner) : INDEX_NONE;
	if (Mine == INDEX_NONE || !CanHold(Prisoner))
	{
		CanteenLocal::Tell(Prisoner, TEXT("Masadaki bardağı getir, doldurulsun."));
		return;
	}
	if (!CanFill(InHand[Mine], Product))
	{
		CanteenLocal::Tell(Prisoner, TEXT("Bardağın dolu."));
		return;
	}
	InHand[Mine].Product = static_cast<uint8>(Product);
	InHand[Mine].UsesLeft = static_cast<uint8>(FMath::Clamp(RowOf(Product)->Uses, 1, 20));
	Prisoner->GetInteractionComponent()->Multicast_PlayReachAnim(ERYHandGesture::Grab, false);
	Multicast_Fx(Prisoner, ECanteenFx::Fill, InHand[Mine].Product);
	ForceNetUpdate();
}

void ADormCanteen::ServerUse(ACH_Prisoner* Prisoner)
{
	// Who, how far: only what is in his own hand. How often: one sip per UseSeconds.
	const int32 Mine = TreatIndex(Prisoner);
	const FRYCanteenRow* Row = Mine != INDEX_NONE ? RowOf(InHand[Mine].Product) : nullptr;
	if (!HasAuthority() || !Row || (Row->Kind != ECanteenKind::Drink && Row->Kind != ECanteenKind::Tea) || InHand[Mine].UsesLeft == 0 || !CanHold(Prisoner) || !TakeTurn(Prisoner, UseSeconds * 0.9f))
	{
		return;
	}
	--InHand[Mine].UsesLeft;
	Prisoner->GetStaminaComponent()->AddStamina(Row->Energy / FMath::Max(1, Row->Uses));
	if (InHand[Mine].UsesLeft == 0 && Row->BoostSeconds > 0.f)
	{
		Prisoner->GetStaminaComponent()->StartBoost(Row->BoostSeconds);
		CanteenLocal::Tell(Prisoner, FString::Printf(TEXT("%.0f saniye daha hızlısın!"), Row->BoostSeconds), ENotifySeverity::Success);
	}
	Multicast_Fx(Prisoner, ECanteenFx::Use, InHand[Mine].Product);
	ForceNetUpdate();
}

bool ADormCanteen::ServerDrop(ACH_Prisoner* Prisoner)
{
	// Who, how far, how often: UCOMP_PrisonerCarry::Server_DropHeld; only what is in his own hand, onto the ground before him
	const int32 Mine = TreatIndex(Prisoner);
	if (!HasAuthority() || Mine == INDEX_NONE || (InHand[Mine].UsesLeft == 0 && !IsTea(InHand[Mine].Product)))
	{
		return false;
	}
	const FCanteenTreat Its = InHand[Mine];
	InHand.RemoveAt(Mine); // out of his hand before anybody can take it from the ground
	if (!ServerLayDown(Prisoner, Its.Product, Its.UsesLeft))
	{
		InHand.Insert(Its, Mine); // ServerWatch goes on with its place
		return false;
	}
	return true;
}

bool ADormCanteen::ServerLayDown(ACH_Prisoner* Prisoner, uint8 Product, int32 Uses)
{
	FVector Ground;
	if (!HasAuthority() || !UCOMP_PrisonerCarry::FindGroundBefore(*Prisoner, 55.f, nullptr, Ground))
	{
		return false;
	}
	const FTransform At(FRotator(0.f, Prisoner->GetActorRotation().Yaw, 0.f), Ground);
	ACanteenItem* Item = GetWorld()->SpawnActorDeferred<ACanteenItem>(ACanteenItem::StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Item)
	{
		return false;
	}
	Item->Canteen = this;
	Item->Product = Product;
	Item->UsesLeft = static_cast<uint8>(FMath::Clamp(Uses, IsTea(Product) ? 0 : 1, 255)); // an empty glass is still a glass
	Item->FinishSpawning(At);
	Multicast_Fx(Prisoner, ECanteenFx::PutDown, Item->Product);
	ForceNetUpdate();
	return true;
}

void ADormCanteen::ServerTake(ACH_Prisoner* Prisoner, ACanteenItem* Item)
{
	// Who: the caller's own body, his hands free. How far: BuyRange from the body the server has for him. How often: BuyCooldown, and it
	// is gone from the ground then.
	if (!HasAuthority() || !IsValid(Item) || Item->Canteen != this || !IsValid(Prisoner) || Prisoner->IsTased() || Prisoner->IsHandsUp()
		|| FVector::Dist(Prisoner->GetActorLocation(), Item->GetActorLocation()) > BuyRange || !TakeTurn(Prisoner, BuyCooldown))
	{
		return;
	}
	const uint8 Product = Item->Product, Uses = Item->UsesLeft;
	const FRYCanteenRow* Row = RowOf(Product);
	if (Row && Row->Kind == ECanteenKind::Cigarette)
	{
		// As many as fit, the rest stays there
		const int32 Takes = FMath::Min<int32>(Uses, Prisoner->GetSmokingComponent()->RoomFor(Ids[Product]));
		if (!Prisoner->GetSmokingComponent()->ServerAdd(Ids[Product], Takes))
		{
			CanteenLocal::Tell(Prisoner, TEXT("Cebinde bu markadan daha fazlasına yer yok."));
			return;
		}
		if (Takes < Uses)
		{
			Item->UsesLeft = static_cast<uint8>(Uses - Takes);
		}
		else
		{
			Item->Destroy();
		}
		CanteenLocal::Tell(Prisoner, FString::Printf(TEXT("%d sigara cebinde. [7] ile bir tane çıkar."), Takes), ENotifySeverity::Success);
		return;
	}
	if (!CanHold(Prisoner) || HasFullHand(Prisoner))
	{
		return;
	}
	Item->Destroy();
	Give(Prisoner, Product, Uses);
}

void ADormCanteen::ServerWatch()
{
	const double Now = GetWorld()->GetTimeSeconds();
	for (int32 i = InHand.Num() - 1; i >= 0; --i)
	{
		ACH_Prisoner* Who = InHand[i].Who;
		const bool bGlass = IsTea(InHand[i].Product); // that stays when it is empty
		const bool bGone = !IsValid(Who) || (InHand[i].UsesLeft == 0 && !bGlass && Now >= NextTurn.FindRef(Who));
		if (!bGone && CanHold(Who) && Who->GetEquippedToolSlot() == 0)
		{
			continue;
		}
		// Used up; or something else is in his hands, or he was knocked down: it was paid for, so it falls to the ground.
		// G-174: or he has sat down at a game table with his tea
		if (bGone || (bGlass && ATableTea::ServerPutOn(Who, InHand[i].UsesLeft, InHand[i].Product)) || !ServerDrop(Who))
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
		// G-210: like [E]. What he has in his hands keeps the button, and so does an open window
		const APlayerController* PC = Prisoner ? Cast<APlayerController>(Prisoner->GetController()) : nullptr;
		return PC && !PC->bShowMouseCursor && CanPoint(Prisoner) && HandleUseKey(Prisoner);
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
	if (Row && Row->Kind == ECanteenKind::Tea && Mine->UsesLeft == 0)
	{
		return FText::FromString(TEXT("Bardak boş: kantinde doldur ya da masaya koy"));
	}
	if (!Row || Mine->UsesLeft == 0 || !CanHold(Prisoner))
	{
		return FText::GetEmpty();
	}
	const FString Name = Row->DisplayName.ToString();
	return FText::FromString(Row->Kind == ECanteenKind::Paper ? Name + TEXT(": biten rulonun yerine tak")
		: FString::Printf(TEXT("[SOL TIK] %s İç (%d/%d)"), *Name, static_cast<int32>(Mine->UsesLeft), Row->Uses));
}

FText ADormCanteen::GetInteractPrompt_Implementation() const
{
	const FRYCanteenRow* Row = RowOf(LookedAt);
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (Row && Prisoner && Row->Kind == ECanteenKind::Tea)
	{
		return !HoldsGlass(Prisoner) ? FText::FromString(Row->DisplayName.ToString() + TEXT(": masadaki boş bardağı getir"))
			: !CanFill(*TreatOf(Prisoner), LookedAt) ? FText::FromString(TEXT("Bardağın dolu")) : RYUseKeys::Line(ERYUse::Use, TEXT("Doldur: ") + Row->DisplayName.ToString());
	}
	if (!IsOpenNow())
	{
		return FText::FromString(TEXT("Kantin kapalı, sabah açılır"));
	}
	if (!Row || !Prisoner || (TreatOf(Prisoner) && Row->Kind != ECanteenKind::Cigarette))
	{
		return FText::GetEmpty();
	}
	const FString Name = Row->DisplayName.ToString();
	return Prisoner->GetStashComponent()->PersonalBlackMarketCoins < Row->Price ? FText::FromString(FString::Printf(TEXT("%s: $%d lazım"), *Name, Row->Price))
		: RYUseKeys::Line(ERYUse::Use, FString::Printf(TEXT("Al: %s ($%d)"), *Name, Row->Price));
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
	UpdateHours(DeltaSeconds);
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
		const float Wanted = i == LookedAt ? 1.f : 0.f;
		const FRYCanteenRow* Row = Lifted[i] != Wanted ? RowOf(i) : nullptr;
		if (Row)
		{
			Lifted[i] = FMath::FInterpConstantTo(Lifted[i], Wanted, DeltaSeconds, 7.f);
			Products[i]->SetRelativeLocation(Row->Place + Lift * FMath::SmoothStep(0.f, 1.f, Lifted[i]));
			Products[i]->SetCustomPrimitiveDataFloat(0, Lifted[i]); // the bright rim in M_Canteen_Lit
		}
	}
	// G-210: only on his own screen
	if (URYFirstPersonHands* Hands = LookedAt != INDEX_NONE && CanPoint(Mine) ? Mine->GetFirstPersonHands() : nullptr)
	{
		Hands->PointAt(Products[LookedAt]->GetComponentLocation() + FVector(0.0, 0.0, CanteenLocal::HalfProduct));
	}
}

void ADormCanteen::PlayAt(USoundBase* Sound, const FVector& At, float Volume) const
{
	if (Sound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, At, FRotator::ZeroRotator, Volume, FMath::FRandRange(0.94f, 1.06f), 0.f, CloseSounds);
	}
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
	case ECanteenFx::Fill:
		PlayAt(Fx == ECanteenFx::Fill ? PourSound : CoinSound, Chest, 0.7f);
		if (bDrink)
		{
			PlayAt(OpenSound, Chest);
		}
		if (Fx == ECanteenFx::Fill && (ShutterUp < 1.f || AtChain > 0.f))
		{
			break; // G-182: nobody stands behind the counter
		}
		KeeperDoes(KeeperServe);
		ServedTo = Who;
		ServeAge = 0.f;
		ShowServed(Row);
		PlayAt(KeeperYesSounds.Num() > 0 ? KeeperYesSounds[FMath::RandHelper(KeeperYesSounds.Num())].Get() : nullptr, Keeper->GetComponentLocation() + FVector(0.0, 0.0, 160.0), 0.8f);
		break;
	case ECanteenFx::NoMoney:
		KeeperDoes(KeeperShrug);
		PlayAt(KeeperNoSound, Keeper->GetComponentLocation() + FVector(0.0, 0.0, 160.0), 0.8f);
		break;
	case ECanteenFx::Use:
	{
		if (FHeld* Mine = HeldBy(Who); Mine && !(Who->IsLocallyControlled() && Mine->UseAge < UseSeconds * 0.6f))
		{
			Mine->UseAge = 0.f;
		}
		Who->PlayOneShot(MouthClip);
		// The swallow while it is at the mouth
		const TWeakObjectPtr<ACH_Prisoner> Weak(Who);
		FTimerHandle Timer;
		GetWorldTimerManager().SetTimer(Timer, FTimerDelegate::CreateWeakLambda(this, [this, Weak]()
		{
			if (const ACH_Prisoner* Still = Weak.Get())
			{
				PlayAt(GulpSound, Still->GetPawnViewLocation(), 0.8f);
			}
		}), UseSeconds * 0.45f, false);
		break;
	}
	case ECanteenFx::PutDown:
		PlayAt(PutDownSound, Chest, 0.6f);
		break;
	}
}

void ADormCanteen::ShowServed(const FRYCanteenRow* Row)
{
	Served->EmptyOverrideMaterials(); // of a glass before it
	Served->SetCustomPrimitiveDataFloat(0, 0.f);
	Served->SetStaticMesh(Row ? (Row->HandMesh ? Row->HandMesh.Get() : Row->Mesh.Get()) : nullptr);
	if (Row && Row->Kind == ECanteenKind::Tea)
	{
		ATableTea::DressGlass(Served, 1.f, Row->DrinkColor);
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
		// G-125: the keeper still has it in his hand
		const bool bComing = ServeAge < ServeSeconds && ServedTo.Get() == Who;
		H->Thing->SetVisibility(!bComing);
		if (!bComing)
		{
			const bool bTea = Row->Kind == ECanteenKind::Tea;
			const float Sip = H->UseAge / FMath::Max(0.1f, UseSeconds);
			UStaticMeshComponent* Thing = H->Thing.Get();
			AClubStage::HoldInHand(Who, Thing, H->bInView, Row->GripHeight, bTea ? CanteenLocal::TeaSip(Sip) : Sip);
			if (bTea)
			{
				// G-174: it gets lower while he swallows; filled again it comes out of the keeper's hand
				const float Level = FMath::Clamp(static_cast<float>(T.UsesLeft) / FMath::Max(1, Row->Uses), 0.f, 1.f);
				H->Level = H->Level < Level ? Level : Sip > 0.45f ? FMath::FInterpConstantTo(H->Level, Level, DeltaSeconds, 0.6f) : H->Level;
				ATableTea::DressGlass(Thing, H->Level, Row->DrinkColor);
				if (URYFirstPersonHands* Hands = H->bInView ? Who->GetFirstPersonHands() : nullptr)
				{
					// To the mouth all the same, although it tips less
					const float Up = FMath::SmoothStep(0.f, 0.28f, Sip) * (1.f - FMath::SmoothStep(0.68f, 1.f, Sip));
					const FTransform InView(Thing->GetRelativeRotation(), Thing->GetRelativeLocation() + FVector(-1.0, -5.0, 7.0) * Up);
					Thing->SetRelativeLocation(InView.GetLocation());
					Hands->HoldInFist(FTransform(InView.GetRotation(), InView.TransformPosition(FVector(0.0, 0.0, Row->GripHeight))), 1.f, false, 1.9f); // its waist
				}
			}
		}
	}
}

// =====================================================================================================================
// G-125: the keeper and his hours
// =====================================================================================================================

FString ADormCanteen::Debug_Picture(float Up, float Chained, UAnimSequence* Clip, float Seconds, int32 Serves)
{
	if (GetWorld()->IsGameWorld())
	{
		return FString();
	}
	CanteenLocal::All.AddUnique(this);
	if (Ids.Num() == 0)
	{
		FillShelf();
	}
	bHoursKnown = true;
	ShutterUp = Up;
	AtChain = Chained;
	PutShutter();
	const FRYCanteenRow* Row = RowOf(Serves);
	ShowServed(Row);
	ServeAge = Row ? 0.f : 100.f;
	const bool bWalks = Clip && Clip == KeeperWalk, bPulls = Clip && Clip == KeeperChain;
	WipeWait = 1000.f;
	LookWait = 1000.f;
	KeeperYaw = bWalks ? 90.f : 0.f;
	if (!bWalks && !bPulls)
	{
		KeeperDoes(Clip);
	}
	constexpr float Dt = 1.f / 30.f;
	for (float T = 0.f; T < FMath::Max(Seconds, Dt); T += Dt)
	{
		UpdateKeeper(Dt, bPulls, bWalks, KeeperYaw);
		Keeper->TickAnimation(Dt, false);
		Keeper->RefreshBoneTransforms();
	}
	Keeper->MarkRenderDynamicDataDirty();
	return FString::Printf(TEXT("%d products, keeper %s at %s, hand %s, serves %d"), Ids.Num(), Keeper->GetSkeletalMeshAsset() ? *Keeper->GetSkeletalMeshAsset()->GetName() : TEXT("none"),
		*Keeper->GetRelativeLocation().ToCompactString(), *GetActorTransform().InverseTransformPosition(Keeper->GetSocketLocation(CanteenLocal::HandBone)).ToCompactString(), Served->IsVisible());
}

bool ADormCanteen::IsOpenNow() const
{
	const AGS_IslandState* Island = GetWorld()->GetGameState<AGS_IslandState>();
	return !Island || Island->CurrentPhase == EDayPhase::Day; // a test map without the island's clock: always
}

void ADormCanteen::PutShutter()
{
	const float Raised = ShutterUp * CanteenLocal::ShutterWay;
	Shutter->SetRelativeLocation(CanteenLocal::ShutterPlace + FVector(0.0, 0.0, Raised));
	Shutter->SetCustomPrimitiveDataFloat(0, Raised); // what is above its box is not drawn
	Chain->SetCustomPrimitiveDataFloat(0, Raised); // runs as fast as his hands pull
	// The sign, the lamps and everything behind the counter go out when it is down
	const float Lit = ShutterUp > 0.02f ? 1.f : 0.f;
	Hut->SetCustomPrimitiveDataFloat(1, Lit);
	Stock->SetCustomPrimitiveDataFloat(1, Lit);
	Keeper->SetCustomPrimitiveDataFloat(1, Lit);
	Served->SetCustomPrimitiveDataFloat(1, Lit);
	KeeperRag->SetCustomPrimitiveDataFloat(1, Lit);
	const bool bSeen = ShutterUp > 0.f;
	Stock->SetVisibility(bSeen);
	Chain->SetVisibility(bSeen);
	for (int32 i = 0; i < Products.Num(); ++i)
	{
		const bool bJar = IsTea(i); // G-182: before the shutter
		Products[i]->SetCustomPrimitiveDataFloat(1, bJar ? 1.f : Lit);
		Products[i]->SetVisibility(bSeen || bJar);
	}
}

void ADormCanteen::UpdateHours(float DeltaSeconds)
{
	const bool bOpen = IsOpenNow();
	const float Wanted = bOpen ? 1.f : 0.f;
	if (!bHoursKnown)
	{
		// Whoever joins in the night finds it shut
		bHoursKnown = true;
		ShutterUp = Wanted;
		AtChain = 1.f - Wanted;
		PutShutter();
	}
	const bool bWork = ShutterUp != Wanted;
	const float Goal = bWork || !bOpen ? 1.f : 0.f;
	const FVector Way = CanteenLocal::AtChainSpot - CanteenLocal::AtCounter;
	const bool bWalks = AtChain != Goal;
	float WantedYaw = 0.f;
	bool bPulls = false;
	if (bWalks)
	{
		WantedYaw = static_cast<float>((Goal > AtChain ? Way : -Way).Rotation().Yaw);
		AtChain = FMath::FInterpConstantTo(AtChain, Goal, DeltaSeconds, KeeperSpeed / static_cast<float>(Way.Size()));
	}
	else if (bWork && FMath::Abs(KeeperYaw) < 12.f)
	{
		bPulls = true;
		ShutterUp = FMath::FInterpConstantTo(ShutterUp, Wanted, DeltaSeconds, ShutterSpeed / CanteenLocal::ShutterWay);
		PutShutter();
	}
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		KeeperYaw = WantedYaw;
		return;
	}

	if (bPulls && ShutterLoop && !(ShutterNoise && ShutterNoise->IsPlaying()))
	{
		ShutterNoise = UGameplayStatics::SpawnSoundAttached(ShutterLoop, Root, NAME_None, CanteenLocal::ShutterPlace, EAttachLocation::KeepRelativeOffset, true, 0.9f, 1.f, 0.f, ShutterFar);
	}
	if (ShutterNoise && (!bPulls || ShutterUp == Wanted))
	{
		ShutterNoise->FadeOut(0.08f, 0.f);
		ShutterNoise = nullptr;
	}
	if (bPulls && ShutterUp == Wanted)
	{
		const FVector Bar = Shutter->GetComponentLocation() - FVector(0.0, 0.0, 100.0);
		if (ShutterStopSound)
		{
			UGameplayStatics::PlaySoundAtLocation(this, ShutterStopSound, Bar, FRotator::ZeroRotator, bOpen ? 0.6f : 1.f, bOpen ? 1.15f : 1.f, 0.f, ShutterFar);
		}
		if (!bOpen)
		{
			PlayAt(ShutterLockSound, Bar);
		}
	}
	UpdateKeeper(DeltaSeconds, bPulls, bWalks, WantedYaw);
}

const ACH_Prisoner* ADormCanteen::FindCustomer() const
{
	const ACH_Prisoner* Nearest = nullptr;
	double Best = 420.0;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const FVector At = GetActorTransform().InverseTransformPosition(It->GetActorLocation());
		if (At.X > 100.0 && At.X < Best && FMath::Abs(At.Y) < 260.0 && FMath::Abs(At.Z) < 250.0)
		{
			Best = At.X;
			Nearest = *It;
		}
	}
	return Nearest;
}

void ADormCanteen::KeeperDoes(UAnimSequence* Clip)
{
	if (Clip && AtChain == 0.f && ShutterUp == 1.f)
	{
		Doing = Clip;
		DoingAge = 0.f;
	}
}

void ADormCanteen::UpdateKeeper(float DeltaSeconds, bool bPulls, bool bWalks, float WantedYaw)
{
	ServeAge += DeltaSeconds;
	// Behind the shutter nobody sees him
	ClosedAge = ShutterUp > 0.f ? 0.f : ClosedAge + DeltaSeconds;
	const bool bSeen = ClosedAge < 0.3f;
	if (Keeper->IsVisible() != bSeen)
	{
		Keeper->SetVisibility(bSeen);
	}
	UABP_ClubPerformer* Anim = Cast<UABP_ClubPerformer>(Keeper->GetAnimInstance());
	if (!bSeen || !Anim)
	{
		Served->SetVisibility(false);
		KeeperRag->SetVisibility(false);
		Doing = nullptr;
		return;
	}
	if (!Keeper->WasRecentlyRendered(0.5f) && !bWalks && !bPulls && GetWorld()->IsGameWorld())
	{
		Doing = nullptr; // nobody looks
		Served->SetVisibility(false);
		KeeperRag->SetVisibility(false);
		if (KeeperYaw != 0.f)
		{
			KeeperYaw = 0.f;
			Keeper->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
		}
		return;
	}

	ClipTime += DeltaSeconds;
	if (bWalks || bPulls)
	{
		Doing = nullptr;
		Anim->Show(bWalks ? KeeperWalk : KeeperChain, ClipTime, true, 0.25f);
	}
	else if (AtChain > 0.f)
	{
		Doing = nullptr;
		Anim->Show(KeeperIdle, ClipTime, true, 0.25f); // turns to the chain
	}
	else
	{
		LookWait -= DeltaSeconds;
		if (LookWait <= 0.f)
		{
			LookWait = 0.3f;
			Customer = FindCustomer();
			const double Now = GetWorld()->GetTimeSeconds();
			if (Customer.IsValid() && !bHadCustomer && !Doing.IsValid() && Now - LastGreet > 20.0)
			{
				LastGreet = Now;
				KeeperDoes(KeeperGreet);
				PlayAt(KeeperYesSounds.Num() > 0 ? KeeperYesSounds[0].Get() : nullptr, Keeper->GetComponentLocation() + FVector(0.0, 0.0, 160.0), 0.7f);
			}
			bHadCustomer = Customer.IsValid();
		}
		if (const ACH_Prisoner* Who = Customer.Get())
		{
			// He turns a little to him; his hands stay clear of the stands on the counter
			const FVector At = GetActorTransform().InverseTransformPosition(Who->GetActorLocation()) - CanteenLocal::AtCounter;
			WantedYaw = FMath::Clamp(static_cast<float>(At.Rotation().Yaw), -5.f, 5.f);
		}
		else if (!Doing.IsValid())
		{
			WipeWait -= DeltaSeconds;
			if (WipeWait <= 0.f)
			{
				WipeWait = FMath::FRandRange(9.f, 20.f);
				KeeperDoes(KeeperWipe);
			}
		}
		UAnimSequence* Clip = Doing.Get();
		DoingAge += DeltaSeconds;
		if (Clip && DoingAge >= Clip->GetPlayLength())
		{
			Doing = nullptr;
			Clip = nullptr;
			ClipTime = 0.f; // the clips end as he stands at the beginning
		}
		Anim->Show(Clip ? Clip : KeeperIdle.Get(), Clip ? DoingAge : ClipTime, Clip == nullptr, 0.25f);
	}
	KeeperYaw = FMath::FixedTurn(KeeperYaw, WantedYaw, (FMath::Abs(FRotator::NormalizeAxis(KeeperYaw - WantedYaw)) > 25.f ? 300.f : 45.f) * DeltaSeconds);
	Keeper->SetRelativeLocationAndRotation(FMath::Lerp(CanteenLocal::AtCounter, CanteenLocal::AtChainSpot, static_cast<double>(AtChain)), FRotator(0.f, KeeperYaw - 90.f, 0.f));

	// In the clip his hand comes up from under the counter with it, and wipes nearly to the end
	Served->SetVisibility(Doing.IsValid() && Doing.Get() == KeeperServe && DoingAge > 0.4f && ServeAge < ServeSeconds);
	KeeperRag->SetVisibility(Doing.IsValid() && Doing.Get() == KeeperWipe && DoingAge > 0.2f && DoingAge < Doing->GetPlayLength() - 0.2f);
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
			Thing->SetRelativeLocationAndRotation(FVector(5.0, 0.0, 1.5), FRotator(90.f, 0.f, 0.f)); // the pack lies on its back
		}
		else if (Row->Kind == ECanteenKind::Tea)
		{
			ATableTea::DressGlass(Thing, static_cast<float>(UsesLeft) / FMath::Max(1, Row->Uses), Row->DrinkColor);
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
	if (!Row)
	{
		return FText::GetEmpty();
	}
	if (Row->Kind == ECanteenKind::Tea && UsesLeft == 0)
	{
		return RYUseKeys::Line(ERYUse::Take, TEXT("Boş Bardağı Al"));
	}
	return RYUseKeys::Line(ERYUse::Take, TEXT("Al: ") + Row->DisplayName.ToString() + (Row->Kind == ECanteenKind::Cigarette ? FString::Printf(TEXT(" (%d sigara)"), static_cast<int32>(UsesLeft)) : FString()));
}
