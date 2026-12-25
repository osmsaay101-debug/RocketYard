#include "Player/COMP_Avatar.h"

#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/PackageName.h"
#include "Player/RYFirstPersonHands.h"

DEFINE_LOG_CATEGORY_STATIC(LogRYAvatar, Log, All); // -LogCmds="LogRYAvatar Verbose": who is dressed when

namespace RYAvatarWear
{
	/** Height: the whole model, joints and all, so nothing slides on the ground or over a joint */
	constexpr float HeightStep = 0.06f;

	/** Small things are not drawn from further away than they can be made out (cm; 0 = always) */
	constexpr float CullAt[FRYAvatar::NumSlots] = { 0.f, 1800.f, 0.f, 2500.f, 2500.f, 0.f, 0.f, 0.f, 0.f, 3500.f, 4000.f };

	constexpr float BlinkSeconds = 0.16f;
	constexpr float RestTick = 0.1f;

	/** The bald head against the one the lamp was made for */
	const FVector LampOnHead(5.56, -1.53, 1.42);
	constexpr float LampSize = 1.12f;
	/** HeadSize grows the head about this point by so much, HeadWide mostly sideways (avatar_kit_g161.py: w_headsize, w_headwide) */
	const FVector HeadMiddle(0.0, -6.2, 121.5);
	constexpr float HeadGrows = 0.12f, HeadWidens = 0.05f;

	/** The skin the older arms were painted for (M_Character_G50) */
	const FLinearColor OldTone(0.56f, 0.50f, 0.465f);

	/** The skin on the texture of the arm wrestling arms (M_ArmW_Skin), as a multiple of the shared body's */
	const FLinearColor WrestleTone(1.03f, 1.12f, 1.48f);

	USkeletalMesh* Load(const TCHAR* Name, TWeakObjectPtr<USkeletalMesh>& Kept)
	{
		if (!Kept.IsValid())
		{
			const FString Package = FString(TEXT("/Game/Art/Characters/Avatar/")) + Name;
			Kept = FPackageName::DoesPackageExist(Package) ? LoadObject<USkeletalMesh>(nullptr, *(Package + TEXT(".") + Name)) : nullptr;
		}
		return Kept.Get();
	}

	/** The morph targets of a look, by name: the parts and the own arms have the ones that reach them */
	TArray<TPair<FName, float>, TInlineAllocator<32>> Shapes(const FRYAvatar& Look)
	{
		static const FName Names[FRYAvatar::NumShapes] = { NAME_None, TEXT("Bulk"), TEXT("Belly"), NAME_None, TEXT("HeadSize"), TEXT("HeadWide"), TEXT("Jaw"), TEXT("Cheeks"),
			TEXT("EyeSize"), TEXT("EyeGap"), TEXT("LidTop"), TEXT("LidTilt"), TEXT("BrowUp"), TEXT("BrowTilt"), TEXT("BrowThick"), TEXT("NoseSize"), TEXT("NoseWide"),
			TEXT("NoseLong"), TEXT("NoseHook"), TEXT("NoseUp"), TEXT("MouthWide"), TEXT("MouthCurve"), TEXT("LipThick"), TEXT("EarSize"), TEXT("EarOut") };
		static const FName Fat(TEXT("Fat")), Thin(TEXT("Thin")), UnderHat(TEXT("UnderHat")), OverCoat(TEXT("OverCoat")), UnderSleeve(TEXT("UnderSleeve"));
		TArray<TPair<FName, float>, TInlineAllocator<32>> Out;
		const float Weight = Look.Shape(ERYAvatarShape::Weight);
		Out.Emplace(Fat, FMath::Max(0.f, Weight));
		Out.Emplace(Thin, FMath::Max(0.f, -Weight));
		for (int32 i = 0; i < FRYAvatar::NumShapes; ++i)
		{
			if (!Names[i].IsNone())
			{
				Out.Emplace(Names[i], Look.Shape(static_cast<ERYAvatarShape>(i)));
			}
		}
		const FRYAvatarPartRow* Hat = FRYAvatarTables::Part(ERYAvatarSlot::Hat, Look.Part(ERYAvatarSlot::Hat));
		const FRYAvatarPartRow* Top = FRYAvatarTables::Part(ERYAvatarSlot::Top, Look.Part(ERYAvatarSlot::Top));
		Out.Emplace(UnderHat, Hat ? Hat->UnderHat : 0.f);
		Out.Emplace(OverCoat, Top ? Top->OverCoat : 0.f);
		Out.Emplace(UnderSleeve, Top ? Top->UnderSleeve : 0.f);
		return Out;
	}
}

using namespace RYAvatarWear;

UCOMP_Avatar::UCOMP_Avatar()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickInterval = RestTick;
	PrimaryComponentTick.TickGroup = TG_PrePhysics;
}

USkeletalMesh* UCOMP_Avatar::BodyMesh()
{
	static TWeakObjectPtr<USkeletalMesh> Kept;
	return Load(TEXT("SK_Av_Body"), Kept);
}

USkeletalMesh* UCOMP_Avatar::OwnArmsMesh()
{
	static TWeakObjectPtr<USkeletalMesh> Kept;
	return Load(TEXT("SK_Av_FPArms"), Kept);
}

void UCOMP_Avatar::SetLeader(USkeletalMeshComponent* InLeader, bool bInAtOnce)
{
	bAtOnce = bInAtOnce;
	if (Leader != InLeader)
	{
		Leader = InLeader;
		LeaderScale = Leader ? Leader->GetRelativeScale3D() : FVector::OneVector;
	}
}

void UCOMP_Avatar::SetOwnHands(URYFirstPersonHands* InHands)
{
	if (OwnHands != InHands)
	{
		OwnHands = InHands;
		if (OwnHands && Look.bSet && !bUnseen)
		{
			DressHands(); // his controller came after the clothes
		}
	}
}

UCOMP_Avatar* UCOMP_Avatar::Of(const USkeletalMeshComponent* Leader)
{
	if (const AActor* Owner = Leader ? Leader->GetOwner() : nullptr)
	{
		for (UActorComponent* It : Owner->GetComponents())
		{
			UCOMP_Avatar* Avatar = Cast<UCOMP_Avatar>(It);
			if (Avatar && Avatar->Leader == Leader)
			{
				return Avatar;
			}
		}
	}
	return nullptr;
}

UCOMP_Avatar* UCOMP_Avatar::Dress(USkeletalMeshComponent* Leader, FName Preset, bool bInAtOnce)
{
	const FRYAvatar Look = FRYAvatarTables::Preset(Preset);
	if (!Leader || !Leader->GetOwner() || !Look.bSet || !BodyMesh())
	{
		return nullptr;
	}
	UCOMP_Avatar* Avatar = Of(Leader);
	if (!Avatar)
	{
		Avatar = NewObject<UCOMP_Avatar>(Leader->GetOwner(), NAME_None, RF_Transient);
		Avatar->SetLeader(Leader, bInAtOnce);
		Avatar->RegisterComponent();
	}
	Avatar->bAtOnce = bInAtOnce;
	Avatar->Wear(Look);
	return Avatar;
}

const FRYAvatarPartRow* UCOMP_Avatar::RowOf(ERYAvatarSlot Slot) const
{
	if (Slot == ERYAvatarSlot::Hair)
	{
		const FRYAvatarPartRow* Hat = FRYAvatarTables::Part(ERYAvatarSlot::Hat, Look.Part(ERYAvatarSlot::Hat));
		if (Hat && Hat->bHidesHair)
		{
			return nullptr;
		}
	}
	return FRYAvatarTables::Part(Slot, Look.Part(Slot));
}

bool UCOMP_Avatar::Wear(const FRYAvatar& InLook)
{
	USkeletalMesh* Body = InLook.bSet ? BodyMesh() : nullptr;
	if (!Leader || !Body)
	{
		return false;
	}
	const bool bNewBody = Leader->GetSkeletalMeshAsset() != Body;
	if (bNewBody)
	{
		Leader->EmptyOverrideMaterials();
		Leader->SetSkeletalMesh(Body); // the same skeleton: the anim graph starts again on the new body
	}
	else if (Look == InLook)
	{
		return true;
	}
	Look = InLook;
	Leader->SetRelativeScale3D(LeaderScale * (1.f + HeightStep * Look.Shape(ERYAvatarShape::Height)));
	// the bounds come from the skeleton, which knows nothing of the belly
	Leader->SetBoundsScale(1.f + 0.15f * FMath::Max3(Look.Shape(ERYAvatarShape::Weight), Look.Shape(ERYAvatarShape::Bulk), Look.Shape(ERYAvatarShape::Belly)));

	// Old clothes stay on until the new ones are here, and nobody is seen before his first ones: the body alone has no trunk
	TArray<FSoftObjectPath> Missing;
	for (int32 i = 0; i < FRYAvatar::NumSlots; ++i)
	{
		const FRYAvatarPartRow* Row = RowOf(static_cast<ERYAvatarSlot>(i));
		if (Row && Row->Mesh.IsPending())
		{
			Missing.Add(Row->Mesh.ToSoftObjectPath());
		}
		if (Row && OwnHands && Row->OwnSleeves.IsPending())
		{
			Missing.Add(Row->OwnSleeves.ToSoftObjectPath());
		}
	}
	if (Loading.IsValid())
	{
		Loading->CancelHandle();
		Loading.Reset();
	}
	const UWorld* World = GetWorld();
	if (Missing.Num() > 0 && !bAtOnce && World && World->IsGameWorld())
	{
		ApplyShapes(); // the body does not wait
		Paint(Leader, ERYAvatarSlot::Num);
		if (bNewBody && !bUnseen && Leader->GetVisibleFlag())
		{
			bUnseen = true;
			Leader->SetVisibility(false);
			UE_LOG(LogRYAvatar, Verbose, TEXT("%s waits for %d parts"), *GetNameSafe(GetOwner()), Missing.Num());
		}
		Loading = UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Missing), FStreamableDelegate::CreateUObject(this, &UCOMP_Avatar::PutOn));
	}
	else
	{
		PutOn();
	}
	return true;
}

void UCOMP_Avatar::PutOn()
{
	if (!Leader || !Leader->GetOwner())
	{
		return;
	}
	for (int32 i = 0; i < FRYAvatar::NumSlots; ++i)
	{
		const ERYAvatarSlot Slot = static_cast<ERYAvatarSlot>(i);
		const FRYAvatarPartRow* Row = RowOf(Slot);
		USkeletalMesh* Mesh = Row ? Row->Mesh.LoadSynchronous() : nullptr;
		if (!Mesh)
		{
			if (Parts[i])
			{
				Parts[i]->DestroyComponent();
				Parts[i] = nullptr;
			}
			continue;
		}
		if (!Parts[i])
		{
			USkeletalMeshComponent* Part = NewObject<USkeletalMeshComponent>(Leader->GetOwner(), NAME_None, RF_Transient);
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->SetGenerateOverlapEvents(false);
			Part->SetCanEverAffectNavigation(false);
			Part->bForceMipStreaming = Leader->bForceMipStreaming;
			Part->bUseBoundsFromLeaderPoseComponent = true;
			Part->bReceivesDecals = Leader->bReceivesDecals;
			Part->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
			const float Far = Leader->LDMaxDrawDistance; // 0: from anywhere
			Part->SetCullDistance(CullAt[i] > 0.f && Far > 0.f ? FMath::Min(CullAt[i], Far) : FMath::Max(CullAt[i], Far));
			Part->SetupAttachment(Leader);
			Part->RegisterComponent();
			Parts[i] = Part;
		}
		USkeletalMeshComponent* Part = Parts[i];
		if (Part->GetSkeletalMeshAsset() != Mesh)
		{
			Part->EmptyOverrideMaterials();
			Part->SetSkeletalMesh(Mesh);
		}
		Part->SetCastShadow(Row->bCastShadow);
		Part->SetLeaderPoseComponent(Leader, true);
		Paint(Part, Slot);
	}
	Paint(Leader, ERYAvatarSlot::Num);
	ApplyShapes();
	if (bUnseen)
	{
		bUnseen = false;
		Leader->SetVisibility(true);
	}
	SyncWithLeader();
	DressHands();
	if (Leader->bForceMipStreaming)
	{
		Sharpen(30.f);
	}
	UE_LOG(LogRYAvatar, Verbose, TEXT("%s is dressed, seen: %d"), *GetNameSafe(GetOwner()), Leader->GetVisibleFlag());
	OnDressed.Broadcast();
}

void UCOMP_Avatar::Sharpen(float Seconds) const
{
	if (Leader)
	{
		Leader->PrestreamTextures(Seconds, false);
	}
	for (USkeletalMeshComponent* Part : Parts)
	{
		if (Part)
		{
			Part->PrestreamTextures(Seconds, false);
		}
	}
}

void UCOMP_Avatar::ApplyShapes()
{
	for (const TPair<FName, float>& It : Shapes(Look))
	{
		Leader->SetMorphTarget(It.Key, It.Value);
		for (USkeletalMeshComponent* Part : Parts)
		{
			if (Part)
			{
				Part->SetMorphTarget(It.Key, It.Value);
			}
		}
	}
	if (!Leader->PrimaryComponentTick.IsTickFunctionRegistered() || (GetWorld() && !GetWorld()->IsGameWorld()))
	{
		Leader->RefreshBoneTransforms(); // pictures from the editor: nobody ticks
	}
	for (USkeletalMeshComponent* Part : Parts)
	{
		if (Part && Part->LeaderPoseComponent.IsValid())
		{
			Part->UpdateFollowerComponent(); // the shapes at once, not with its next tick: a follower never refreshes by itself
		}
	}
}

void UCOMP_Avatar::Paint(UMeshComponent* On, ERYAvatarSlot Slot) const
{
	const bool bBody = Slot == ERYAvatarSlot::Num;
	const FRYAvatarPartRow* Row = bBody ? nullptr : FRYAvatarTables::Part(Slot, Look.Part(Slot));
	auto Chosen = [this](ERYAvatarColor Which, const FLinearColor& Else)
	{
		const FRYAvatarColorRow* Color = Which == ERYAvatarColor::Num ? nullptr : FRYAvatarTables::Color(FRYAvatar::PaletteOf(Which), Look.Color(Which));
		return Color ? Color->Color : Else;
	};
	auto Made = [Row](int32 i) { return Row && Row->Tints.IsValidIndex(i) ? Row->Tints[i] : FLinearColor::White; };

	const USkinnedMeshComponent* Skinned = Cast<USkinnedMeshComponent>(On);
	const USkeletalMesh* Mesh = Skinned ? Cast<USkeletalMesh>(Skinned->GetSkinnedAsset()) : nullptr;
	for (int32 i = 0; Mesh && i < Mesh->GetMaterials().Num(); ++i)
	{
		UMaterialInterface* Base = Mesh->GetMaterials()[i].MaterialInterface;
		if (!Base)
		{
			continue;
		}
		UMaterialInstanceDynamic* Paint = Cast<UMaterialInstanceDynamic>(On->GetMaterial(i));
		if (!Paint || Paint->Parent != Base)
		{
			Paint = UMaterialInstanceDynamic::Create(Base, On);
			On->SetMaterial(i, Paint);
		}
		Paint->SetVectorParameterValue(TEXT("SkinTone"), Chosen(ERYAvatarColor::Skin, OldTone));
		if (bBody)
		{
			// stubble has the beard's colour; TintC is the iris
			Paint->SetVectorParameterValue(TEXT("StubbleColor"), Chosen(ERYAvatarColor::Beard, Chosen(ERYAvatarColor::Hair, FLinearColor(0.05f, 0.03f, 0.02f))));
			Paint->SetVectorParameterValue(TEXT("TintC"), Chosen(ERYAvatarColor::Eyes, FLinearColor(0.22f, 0.12f, 0.05f)));
			Paint->SetScalarParameterValue(TEXT("Stubble"), Look.Mark(ERYAvatarMark::Stubble));
			Paint->SetScalarParameterValue(TEXT("Scar"), Look.Mark(ERYAvatarMark::Scar));
			Paint->SetScalarParameterValue(TEXT("Freckles"), Look.Mark(ERYAvatarMark::Freckles));
		}
		else
		{
			Paint->SetVectorParameterValue(TEXT("TintA"), Chosen(FRYAvatar::ColorOf(Slot), Made(0)));
			Paint->SetVectorParameterValue(TEXT("TintB"), Chosen(FRYAvatar::ColorOf(Slot, true), Row && Row->Tints.Num() < 2 ? Chosen(FRYAvatar::ColorOf(Slot), Made(0)) : Made(1))); // one colour: all of it
			Paint->SetVectorParameterValue(TEXT("TintC"), Made(2)); // not the player's to choose
		}
	}
}

void UCOMP_Avatar::DressHands()
{
	USkeletalMesh* Arms = OwnHands ? OwnArmsMesh() : nullptr;
	if (!Arms)
	{
		return;
	}
	OwnHands->SetHandMesh(Arms);
	Paint(OwnHands, ERYAvatarSlot::Num);
	const FRYAvatarPartRow* Top = RowOf(ERYAvatarSlot::Top);
	OwnHands->SetSleeve(Top ? Top->OwnSleeves.LoadSynchronous() : nullptr);
	if (UMeshComponent* Sleeve = OwnHands->GetSleeve())
	{
		Paint(Sleeve, ERYAvatarSlot::Top);
	}
	TMap<FName, float> Morphs;
	for (const TPair<FName, float>& It : Shapes(Look))
	{
		if (It.Value != 0.f)
		{
			Morphs.Add(It.Key, It.Value);
		}
	}
	OwnHands->SetShapes(Morphs);
}

bool UCOMP_Avatar::GetCard(FTransform& OutCard) const
{
	const FRYAvatarPartRow* Top = RowOf(ERYAvatarSlot::Top);
	if (!Top || !Top->bCard)
	{
		return false;
	}
	// Three points of the card go along with the shapes; together they are the card on this belly
	const FVector Up = Top->CardUp.GetSafeNormal(), Side = FVector::CrossProduct(Top->CardNormal, Top->CardUp).GetSafeNormal();
	FVector At[3] = { Top->CardAt, Top->CardAt + Up * 3.0, Top->CardAt + Side * 3.0 };
	const float Weight = Look.Shape(ERYAvatarShape::Weight);
	const float By[4] = { FMath::Max(0.f, Weight), FMath::Max(0.f, -Weight), Look.Shape(ERYAvatarShape::Bulk), Look.Shape(ERYAvatarShape::Belly) };
	for (int32 s = 0; s < 4; ++s)
	{
		for (int32 p = 0; p < 3; ++p)
		{
			if (Top->CardMoves.IsValidIndex(s * 3 + p))
			{
				At[p] += Top->CardMoves[s * 3 + p] * By[s];
			}
		}
	}
	FVector Normal = FVector::CrossProduct(At[1] - At[0], At[2] - At[0]).GetSafeNormal(); // up x (normal x up) = normal
	if (Normal.IsNearlyZero())
	{
		Normal = Top->CardNormal.GetSafeNormal();
	}
	OutCard = FTransform(FRotationMatrix::MakeFromXZ(Normal, At[1] - At[0]).ToQuat(), At[0]);
	return true;
}

void UCOMP_Avatar::GetHeadlamp(FVector& OutShift, float& OutScale) const
{
	const FRYAvatarPartRow* Hat = RowOf(ERYAvatarSlot::Hat);
	const float Grows = HeadGrows * Look.Shape(ERYAvatarShape::HeadSize);
	OutScale = LampSize * (Hat ? Hat->HeadlampScale : 1.f) * (1.f + Grows + HeadWidens * Look.Shape(ERYAvatarShape::HeadWide)) * (1.f + HeightStep * Look.Shape(ERYAvatarShape::Height));
	// the lamp's own middle is the head's, 23 cm above the point everything grows from
	OutShift = LampOnHead + (Hat ? Hat->HeadlampShift : FVector::ZeroVector) + (FVector(0.0, -2.0, 144.5) - HeadMiddle) * Grows;
}

FLinearColor UCOMP_Avatar::GetSkinTint() const
{
	const FRYAvatarColorRow* Skin = FRYAvatarTables::Color(ERYAvatarPalette::Skin, Look.Color(ERYAvatarColor::Skin));
	return Skin ? FLinearColor(Skin->Color.R / WrestleTone.R, Skin->Color.G / WrestleTone.G, Skin->Color.B / WrestleTone.B) : FLinearColor::White;
}

FLinearColor UCOMP_Avatar::GetTopColor() const
{
	const USkeletalMeshComponent* Top = GetPart(ERYAvatarSlot::Top);
	FLinearColor Color(0.f, 0.f, 0.f, 0.f);
	if (const UMaterialInterface* Cloth = Top ? Top->GetMaterial(0) : nullptr)
	{
		Color.A = Cloth->GetVectorParameterValue(FMaterialParameterInfo(TEXT("TintA")), Color) ? 1.f : 0.f;
	}
	return Color;
}

float UCOMP_Avatar::GetBellyGrowth() const
{
	// w_fat and w_belly of Tools/Blender/avatar_kit_g161.py, at the navel
	return 1.f + 0.47f * FMath::Max(0.f, Look.Shape(ERYAvatarShape::Weight)) + 0.46f * Look.Shape(ERYAvatarShape::Belly) + 0.04f * Look.Shape(ERYAvatarShape::Bulk);
}

float UCOMP_Avatar::GetArmSpread() const
{
	const float Fat = FMath::Max(0.f, Look.Shape(ERYAvatarShape::Weight)), Bulk = Look.Shape(ERYAvatarShape::Bulk), Belly = Look.Shape(ERYAvatarShape::Belly);
	return FMath::Min(22.f, 14.f * Fat + 9.f * Bulk + 3.f * Belly);
}

void UCOMP_Avatar::SyncWithLeader()
{
	if (!Leader)
	{
		return;
	}
	const bool bVisible = Leader->GetVisibleFlag();
	const TArray<float>& Data = Leader->GetCustomPrimitiveData().Data;
	for (USkeletalMeshComponent* Part : Parts)
	{
		if (!Part)
		{
			continue;
		}
		if (Part->GetVisibleFlag() != bVisible)
		{
			Part->SetVisibility(bVisible);
		}
		if (Part->bHiddenInGame != Leader->bHiddenInGame)
		{
			Part->SetHiddenInGame(Leader->bHiddenInGame);
		}
		if (Part->bOwnerNoSee != Leader->bOwnerNoSee)
		{
			Part->SetOwnerNoSee(Leader->bOwnerNoSee);
		}
		if (Part->bOnlyOwnerSee != Leader->bOnlyOwnerSee)
		{
			Part->SetOnlyOwnerSee(Leader->bOnlyOwnerSee);
		}
		if (Part->bCastHiddenShadow != Leader->bCastHiddenShadow)
		{
			Part->SetCastHiddenShadow(Leader->bCastHiddenShadow);
		}
		const FLightingChannels& Now = Part->LightingChannels, & Want = Leader->LightingChannels;
		if (Now.bChannel0 != Want.bChannel0 || Now.bChannel1 != Want.bChannel1 || Now.bChannel2 != Want.bChannel2)
		{
			Part->SetLightingChannels(Want.bChannel0, Want.bChannel1, Want.bChannel2);
		}
		if (Data.Num() > 0 && Part->GetCustomPrimitiveData().Data != Data)
		{
			for (int32 i = 0; i < Data.Num(); ++i)
			{
				Part->SetCustomPrimitiveDataFloat(i, Data[i]);
			}
		}
	}
}

void UCOMP_Avatar::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	SyncWithLeader();
	if (!bBlinks || !Leader || !Look.bSet || !Leader->WasRecentlyRendered(0.3f))
	{
		return;
	}
	static const FName Blink(TEXT("Blink"));
	if (BlinkAge < 0.f)
	{
		NextBlink -= DeltaTime;
		if (NextBlink > 0.f)
		{
			return;
		}
		BlinkAge = 0.f;
		SetComponentTickInterval(0.f); // every frame while the lids move
		return;
	}
	BlinkAge += DeltaTime;
	const bool bOver = BlinkAge >= BlinkSeconds;
	Leader->SetMorphTarget(Blink, bOver ? 0.f : FMath::Sin(PI * BlinkAge / BlinkSeconds));
	if (bOver)
	{
		BlinkAge = -1.f;
		NextBlink = FMath::FRand() < 0.15f ? 0.15f : FMath::FRandRange(2.2f, 5.5f);
		SetComponentTickInterval(RestTick);
	}
}

void UCOMP_Avatar::OnComponentDestroyed(bool bDestroyingHierarchy)
{
	if (Loading.IsValid())
	{
		Loading->CancelHandle();
		Loading.Reset();
	}
	for (TObjectPtr<USkeletalMeshComponent>& Part : Parts)
	{
		if (Part && !Part->IsBeingDestroyed())
		{
			Part->DestroyComponent();
		}
		Part = nullptr;
	}
	Super::OnComponentDestroyed(bDestroyingHierarchy);
}
