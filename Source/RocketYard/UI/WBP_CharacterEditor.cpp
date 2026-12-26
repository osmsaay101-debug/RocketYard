#include "UI/WBP_CharacterEditor.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/CanvasPanel.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/Slider.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WrapBox.h"
#include "Components/WrapBoxSlot.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UI/CharacterPreviewStage.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/WBP_SettingsPanel.h"

namespace EditorLocal
{
	struct FCategory
	{
		const TCHAR* Name;
		ERYStageView View;
	};
	const FCategory Categories[] = {
		{ TEXT("HAZIR"), ERYStageView::Body },
		{ TEXT("VÜCUT"), ERYStageView::Body },
		{ TEXT("YÜZ"), ERYStageView::Head },
		{ TEXT("GÖZ VE KAŞ"), ERYStageView::Head },
		{ TEXT("BURUN VE AĞIZ"), ERYStageView::Head },
		{ TEXT("SAÇ"), ERYStageView::Head },
		{ TEXT("SAKAL VE BIYIK"), ERYStageView::Head },
		{ TEXT("ŞAPKA"), ERYStageView::Head },
		{ TEXT("GÖZLÜK VE TAKI"), ERYStageView::Head },
		{ TEXT("ÜST"), ERYStageView::Chest },
		{ TEXT("ALT VE AYAKKABI"), ERYStageView::Legs },
	};
	const TCHAR* const ClipNames[ACharacterPreviewStage::NumClips] = { TEXT("DURUYOR"), TEXT("YÜRÜYOR"), TEXT("KOŞUYOR"), TEXT("TAŞIYOR") };

	/** What a skin tone looks like on the skin's own picture */
	FLinearColor Swatch(const FRYAvatarColorRow& Row)
	{
		const FLinearColor C = Row.Palette == ERYAvatarPalette::Skin ? Row.Color * FLinearColor(1.25f, 0.86f, 0.70f) : Row.Color;
		return FLinearColor(FMath::Min(C.R, 1.f), FMath::Min(C.G, 1.f), FMath::Min(C.B, 1.f), 1.f);
	}
}

using namespace EditorLocal;
using RYUI = FRocketYardUIBuilder;

UWBP_CharacterEditor* UWBP_CharacterEditor::OpenFor(APlayerController* Owner, int32 ZOrder)
{
	UWBP_CharacterEditor* Window = Owner ? CreateWidget<UWBP_CharacterEditor>(Owner, StaticClass()) : nullptr;
	if (Window)
	{
		Window->AddToViewport(ZOrder);
		Window->SetKeyboardFocus();
	}
	return Window;
}

FName UWBP_CharacterEditor::Fresh(const TCHAR* Base)
{
	return FName(*FString::Printf(TEXT("%s_%d"), Base, NextName++)); // a page is built again while the old one still waits for the garbage collector
}

TSharedRef<SWidget> UWBP_CharacterEditor::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		Look = FRYAvatarTables::LoadOwn();
		if (!Look.bSet)
		{
			Look = FRYAvatarTables::Clean(FRYAvatarTables::Preset(TEXT("Prisoner_1")));
		}
		Look.bSet = true;
		Saved = Look;
		BuildLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_CharacterEditor::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);
}

void UWBP_CharacterEditor::NativeDestruct()
{
	if (Stage)
	{
		Stage->Destroy();
		Stage = nullptr;
	}
	Super::NativeDestruct();
}

void UWBP_CharacterEditor::Bind(UButton* Button, TFunction<void()> Fn, bool bOfPage)
{
	USettingsPanelClick* Click = NewObject<USettingsPanelClick>(this);
	Click->Callback = MoveTemp(Fn);
	(bOfPage ? PageHandlers : FrameHandlers).Add(Click);
	Button->OnClicked.AddDynamic(Click, &USettingsPanelClick::HandleClicked);
}

// ---------------------------------------------------------------------------------------------------------------------
// The window
// ---------------------------------------------------------------------------------------------------------------------

void UWBP_CharacterEditor::MakeStage()
{
	UWorld* World = GetWorld();
	if (Stage || !World)
	{
		return;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags = RF_Transient;
	Stage = World->SpawnActor<ACharacterPreviewStage>(FVector(0.0, 0.0, -5000.0), FRotator::ZeroRotator, Params);
	if (!Stage)
	{
		return;
	}
	Stage->SetStageActive(true);
	Stage->Show(Look);
	FSlateBrush Brush;
	Brush.DrawAs = ESlateBrushDrawType::Image;
	Brush.ImageSize = FVector2D(ACharacterPreviewStage::Width, ACharacterPreviewStage::Height);
	if (UMaterialInterface* Opaque = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/UI/Avatar/M_UI_AvatarStage.M_UI_AvatarStage"))) // the capture has no alpha of its own
	{
		UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Opaque, this);
		Mid->SetTextureParameterValue(TEXT("PreviewRT"), Stage->GetRenderTarget());
		Brush.SetResourceObject(Mid);
	}
	else
	{
		Brush.SetResourceObject(Stage->GetRenderTarget());
	}
	Picture->SetBrush(Brush);
}

void UWBP_CharacterEditor::BuildLayout()
{
	UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("AvatarRoot"));
	WidgetTree->RootWidget = Root;
	const FRYWindow Window = RYUI::AddWindow(WidgetTree, Root, TEXT("Avatar"), TEXT("KARAKTER"), FVector2D(1500.f, 960.f));
	Bind(Window.CloseX, [this]() { Close(); }, false);

	UHorizontalBox* Body = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("AvatarBody"));
	if (UVerticalBoxSlot* S = Window.Main->AddChildToVerticalBox(Body))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	// left: what to change
	UVerticalBox* Rail = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("AvatarRail"));
	USizeBox* RailSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("AvatarRailSize"));
	RailSize->SetWidthOverride(236.f);
	RailSize->AddChild(Rail);
	Body->AddChildToHorizontalBox(RailSize);
	for (int32 i = 0; i < UE_ARRAY_COUNT(Categories); ++i)
	{
		USizeBox* Size = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Fresh(TEXT("CatSize")));
		Size->SetHeightOverride(50.f);
		UButton* Button = RYUI::MakeFlatButton(WidgetTree, *FString::Printf(TEXT("Btn_Cat%d"), i), Categories[i].Name, 14, RYStyle::BtnFill);
		Size->AddChild(Button);
		CategoryButtons.Add(Button);
		Bind(Button, [this, i]() { ShowCategory(i); }, false);
		RYUI::AddToVBox(Rail, Size, 4.f);
	}

	// middle: the choices
	USizeBox* PageSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("AvatarPageSize"));
	PageSize->SetWidthOverride(560.f);
	Page = WidgetTree->ConstructWidget<UScrollBox>(UScrollBox::StaticClass(), TEXT("AvatarPage"));
	PageSize->AddChild(Page);
	if (UHorizontalBoxSlot* S = Body->AddChildToHorizontalBox(PageSize))
	{
		S->SetPadding(FMargin(20.f, 0.f, 20.f, 0.f));
	}

	// right: the prisoner himself
	UVerticalBox* Right = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("AvatarRight"));
	if (UHorizontalBoxSlot* S = Body->AddChildToHorizontalBox(Right))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}
	UBorder* Rim = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("AvatarPictureRim"));
	Rim->SetBrush(RYUI::MakeRoundedBrush(RYStyle::TrackFill, RYStyle::GlassRim, 8.f, 1.f));
	Rim->SetPadding(FMargin(2.f));
	Rim->SetHorizontalAlignment(HAlign_Center);
	Rim->SetVerticalAlignment(VAlign_Center);
	USizeBox* PictureSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("AvatarPictureSize"));
	PictureSize->SetWidthOverride(570.f);
	PictureSize->SetHeightOverride(690.f);
	Picture = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("AvatarPicture"));
	PictureSize->AddChild(Picture);
	Rim->SetContent(PictureSize);
	if (UVerticalBoxSlot* S = Right->AddChildToVerticalBox(Rim))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}
	UHorizontalBox* Under = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("AvatarUnder"));
	if (UVerticalBoxSlot* S = Right->AddChildToVerticalBox(Under))
	{
		S->SetPadding(FMargin(0.f, 10.f, 0.f, 0.f));
	}
	UTextBlock* Hint = RYUI::MakeText(WidgetTree, TEXT("Txt_AvatarHint"), TEXT("Sürükle: döndür   Tekerlek: yakınlaş"), 13, RYStyle::TextDim);
	Hint->SetAutoWrapText(false);
	if (UHorizontalBoxSlot* S = Under->AddChildToHorizontalBox(Hint))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}
	USizeBox* MoveSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("AvatarMoveSize"));
	MoveSize->SetWidthOverride(170.f);
	MoveSize->SetHeightOverride(40.f);
	UButton* Move = RYUI::MakeFlatButton(WidgetTree, TEXT("Btn_AvatarMove"), ClipNames[0], 14, RYStyle::BtnFill);
	MoveSize->AddChild(Move);
	Under->AddChildToHorizontalBox(MoveSize);
	Bind(Move, [this, Move]()
	{
		Clip = (Clip + 1) % ACharacterPreviewStage::NumClips;
		if (UTextBlock* Label = Cast<UTextBlock>(Move->GetContent()))
		{
			Label->SetText(FText::FromString(ClipNames[Clip]));
		}
		if (Stage)
		{
			Stage->PlayClip(Clip);
		}
	}, false);

	UHorizontalBox* Footer = RYUI::AddFooter(WidgetTree, Window.Main, TEXT("AvatarFooter"));
	Bind(RYUI::AddFooterButton(WidgetTree, Footer, TEXT("Btn_AvatarRandom"), TEXT("RASTGELE"), RYStyle::BtnFill), [this]()
	{
		FRandomStream Dice(FMath::Rand());
		Wear(FRYAvatarTables::Random(Dice));
	}, false);
	Bind(RYUI::AddFooterButton(WidgetTree, Footer, TEXT("Btn_AvatarBack"), TEXT("GERİ AL"), RYStyle::BtnFill), [this]() { Wear(Saved); }, false);
	Status = RYUI::MakeText(WidgetTree, TEXT("Txt_AvatarStatus"), TEXT(""), 15, RYStyle::TextDim);
	Status->SetAutoWrapText(false);
	if (UHorizontalBoxSlot* S = Footer->AddChildToHorizontalBox(Status))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(20.f, 0.f, 10.f, 0.f));
	}
	Bind(RYUI::AddFooterButton(WidgetTree, Footer, TEXT("Btn_AvatarClose"), TEXT("KAPAT"), RYStyle::BtnFill), [this]() { Close(); }, false);
	Bind(RYUI::AddFooterButton(WidgetTree, Footer, TEXT("Btn_AvatarSave"), TEXT("KAYDET"), RYStyle::Accent), [this]() { Save(); }, false);

	MakeStage();
	ShowCategory(1);
}

void UWBP_CharacterEditor::ShowCategory(int32 Index)
{
	Category = FMath::Clamp(Index, 0, UE_ARRAY_COUNT(Categories) - 1);
	for (int32 i = 0; i < CategoryButtons.Num(); ++i)
	{
		RYUI::StyleButton(CategoryButtons[i], i == Category ? RYStyle::Accent : RYStyle::BtnFill);
	}
	if (Stage)
	{
		Stage->SetView(Categories[Category].View);
	}
	BuildPage();
	Page->ScrollToStart();
}

// ---------------------------------------------------------------------------------------------------------------------
// One page of choices
// ---------------------------------------------------------------------------------------------------------------------

void UWBP_CharacterEditor::BuildPage()
{
	const float Scrolled = Page->GetScrollOffset();
	Page->ClearChildren();
	PageHandlers.Reset();
	Page->AddChild(WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), Fresh(TEXT("PageBox"))));
	switch (Category)
	{
	case 0:
		AddReadyMade();
		break;
	case 1:
		AddColors(TEXT("TEN"), ERYAvatarColor::Skin, false);
		AddShape(TEXT("Kilo"), ERYAvatarShape::Weight);
		AddShape(TEXT("Kas"), ERYAvatarShape::Bulk);
		AddShape(TEXT("Göbek"), ERYAvatarShape::Belly);
		AddShape(TEXT("Boy"), ERYAvatarShape::Height);
		AddMark(TEXT("Çil"), ERYAvatarMark::Freckles);
		AddMark(TEXT("Yara izi"), ERYAvatarMark::Scar);
		break;
	case 2:
		AddShape(TEXT("Kafa büyüklüğü"), ERYAvatarShape::HeadSize);
		AddShape(TEXT("Kafa genişliği"), ERYAvatarShape::HeadWide);
		AddShape(TEXT("Çene"), ERYAvatarShape::Jaw);
		AddShape(TEXT("Yanaklar"), ERYAvatarShape::Cheeks);
		AddShape(TEXT("Kulak büyüklüğü"), ERYAvatarShape::EarSize);
		AddShape(TEXT("Kepçe kulak"), ERYAvatarShape::EarOut);
		break;
	case 3:
		AddColors(TEXT("GÖZ RENGİ"), ERYAvatarColor::Eyes, false);
		AddShape(TEXT("Göz büyüklüğü"), ERYAvatarShape::EyeSize);
		AddShape(TEXT("Göz aralığı"), ERYAvatarShape::EyeGap);
		AddShape(TEXT("Göz kapağı"), ERYAvatarShape::LidTop);
		AddShape(TEXT("Göz eğimi"), ERYAvatarShape::LidTilt);
		AddShape(TEXT("Alt göz kapağı"), ERYAvatarShape::LidLow);
		AddParts(TEXT("KAŞ"), ERYAvatarSlot::Brows);
		AddColors(TEXT("KAŞ RENGİ"), ERYAvatarColor::Brows, false);
		AddShape(TEXT("Kaş yüksekliği"), ERYAvatarShape::BrowUp);
		AddShape(TEXT("Kaş eğimi"), ERYAvatarShape::BrowTilt);
		AddShape(TEXT("Kaş kalınlığı"), ERYAvatarShape::BrowThick);
		AddShape(TEXT("Tek kaş"), ERYAvatarShape::BrowOne);
		break;
	case 4:
		AddShape(TEXT("Burun büyüklüğü"), ERYAvatarShape::NoseSize);
		AddShape(TEXT("Burun genişliği"), ERYAvatarShape::NoseWide);
		AddShape(TEXT("Burun uzunluğu"), ERYAvatarShape::NoseLong);
		AddShape(TEXT("Burun kemeri"), ERYAvatarShape::NoseHook);
		AddShape(TEXT("Burun ucu"), ERYAvatarShape::NoseUp);
		AddShape(TEXT("Ağız genişliği"), ERYAvatarShape::MouthWide);
		AddShape(TEXT("Ağız ifadesi"), ERYAvatarShape::MouthCurve);
		AddShape(TEXT("Çarpık gülüş"), ERYAvatarShape::MouthSide);
		AddShape(TEXT("Dudak kalınlığı"), ERYAvatarShape::LipThick);
		break;
	case 5:
		AddParts(TEXT("SAÇ"), ERYAvatarSlot::Hair);
		AddColors(TEXT("SAÇ RENGİ"), ERYAvatarColor::Hair, false);
		break;
	case 6:
		AddMark(TEXT("Kirli sakal"), ERYAvatarMark::Stubble);
		AddParts(TEXT("SAKAL"), ERYAvatarSlot::Beard);
		AddColors(TEXT("SAKAL RENGİ"), ERYAvatarColor::Beard, false);
		AddParts(TEXT("BIYIK"), ERYAvatarSlot::Moustache);
		AddColors(TEXT("BIYIK RENGİ"), ERYAvatarColor::Moustache, false);
		break;
	case 7:
		AddParts(TEXT("ŞAPKA"), ERYAvatarSlot::Hat);
		AddPartColors(ERYAvatarSlot::Hat);
		break;
	case 8:
		AddParts(TEXT("GÖZLÜK"), ERYAvatarSlot::Glasses);
		AddPartColors(ERYAvatarSlot::Glasses);
		AddParts(TEXT("AKSESUAR"), ERYAvatarSlot::Extra);
		AddPartColors(ERYAvatarSlot::Extra);
		break;
	case 9:
		AddParts(TEXT("ÜST"), ERYAvatarSlot::Top);
		AddPartColors(ERYAvatarSlot::Top);
		break;
	default:
		AddParts(TEXT("ALT"), ERYAvatarSlot::Pants);
		AddPartColors(ERYAvatarSlot::Pants);
		AddParts(TEXT("AYAKKABI"), ERYAvatarSlot::Shoes);
		AddPartColors(ERYAvatarSlot::Shoes);
		break;
	}
	Page->SetScrollOffset(Scrolled);
}

void UWBP_CharacterEditor::AddSlider(const FString& Label, float Min, float Value, TFunction<void(float)> Set)
{
	UHorizontalBox* Row = RYUI::AddRow(WidgetTree, CastChecked<UVerticalBox>(Page->GetChildAt(0)), Fresh(TEXT("AvatarRow")), Label, 300.f);
	USlider* Slider = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), Fresh(TEXT("AvatarSlider")));
	Slider->SetMinValue(Min);
	Slider->SetMaxValue(1.f);
	Slider->SetStepSize(0.02f);
	Slider->SetValue(Value);
	Slider->SetSliderBarColor(RYStyle::GlassRim);
	Slider->SetSliderHandleColor(RYStyle::Accent);
	if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(Slider))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}
	UAvatarSliderMoved* Moved = NewObject<UAvatarSliderMoved>(this);
	Moved->Callback = [this, Min, Set = MoveTemp(Set)](float Now)
	{
		Set(Min < 0.f && FMath::Abs(Now) < 0.05f ? 0.f : Now); // the middle is easy to find again
		Changed(false);
	};
	PageHandlers.Add(Moved);
	Slider->OnValueChanged.AddDynamic(Moved, &UAvatarSliderMoved::HandleMoved);
}

void UWBP_CharacterEditor::AddShape(const FString& Label, ERYAvatarShape Which)
{
	AddSlider(Label, FRYAvatar::MinOf(Which), Look.Shape(Which), [this, Which](float Now) { Look.SetShape(Which, Now); });
}

void UWBP_CharacterEditor::AddMark(const FString& Label, ERYAvatarMark Which)
{
	AddSlider(Label, 0.f, Look.Mark(Which), [this, Which](float Now) { Look.SetMark(Which, Now); });
}

UWrapBox* UWBP_CharacterEditor::AddWrap(const FString& Title)
{
	UVerticalBox* Box = CastChecked<UVerticalBox>(Page->GetChildAt(0));
	RYUI::AddSectionTitle(WidgetTree, Box, Fresh(TEXT("AvatarTitle")), Title);
	UWrapBox* Wrap = WidgetTree->ConstructWidget<UWrapBox>(UWrapBox::StaticClass(), Fresh(TEXT("AvatarWrap")));
	Wrap->SetInnerSlotPadding(FVector2D(8.f, 8.f));
	if (UVerticalBoxSlot* S = Box->AddChildToVerticalBox(Wrap))
	{
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 12.f));
	}
	return Wrap;
}

UButton* UWBP_CharacterEditor::AddTile(UWrapBox* Wrap, const FString& Label, UTexture2D* Icon, bool bChosen)
{
	USizeBox* Size = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Fresh(TEXT("AvatarTileSize")));
	Size->SetWidthOverride(124.f);
	Size->SetHeightOverride(Icon ? 150.f : 56.f);
	UButton* Button = RYUI::MakeFlatButton(WidgetTree, Fresh(TEXT("AvatarTile")), FString(), 12, bChosen ? RYStyle::Accent : RYStyle::GlassFillHi);
	UVerticalBox* Stack = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), Fresh(TEXT("AvatarTileBox")));
	if (Icon)
	{
		UImage* Image = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), Fresh(TEXT("AvatarTileIcon")));
		FSlateBrush Brush; // its size has to be in the brush: the override only reaches an image that is on the screen already
		Brush.SetResourceObject(Icon);
		Brush.ImageSize = FVector2D(96.f, 96.f);
		Image->SetBrush(Brush);
		RYUI::AddToVBox(Stack, Image, 2.f, HAlign_Center);
	}
	UTextBlock* Name = RYUI::MakeText(WidgetTree, Fresh(TEXT("AvatarTileName")), Label, 11, RYStyle::TextMain);
	Name->SetJustification(ETextJustify::Center);
	Name->SetWrapTextAt(116.f); // long names take two lines
	RYUI::AddToVBox(Stack, Name, 0.f, HAlign_Center);
	Button->SetContent(Stack);
	if (UButtonSlot* S = Cast<UButtonSlot>(Button->GetContentSlot()))
	{
		S->SetPadding(FMargin(2.f));
		S->SetVerticalAlignment(VAlign_Center);
	}
	Size->AddChild(Button);
	Wrap->AddChildToWrapBox(Size);
	return Button;
}

void UWBP_CharacterEditor::AddParts(const FString& Title, ERYAvatarSlot Kind)
{
	UWrapBox* Wrap = AddWrap(Title);
	const TArray<const FRYAvatarPartRow*> All = FRYAvatarTables::PartsOf(Kind);
	const bool bCanBeBare = Kind != ERYAvatarSlot::Top && Kind != ERYAvatarSlot::Pants && Kind != ERYAvatarSlot::Shoes;
	auto Pick = [this, Kind](uint8 Code)
	{
		Look.Part(Kind) = Code;
		// a new thing comes in its own colours; hair keeps the colour of whoever has it
		for (const bool bSecond : { false, true })
		{
			const ERYAvatarColor Which = FRYAvatar::ColorOf(Kind, bSecond);
			if (Which != ERYAvatarColor::Num && FRYAvatar::PaletteOf(Which) == ERYAvatarPalette::Cloth)
			{
				Look.Color(Which) = 0;
			}
		}
		Changed(true);
	};
	const bool bPictures = All.ContainsByPredicate([](const FRYAvatarPartRow* Row) { return !Row->Icon.IsNull(); });
	if (bCanBeBare)
	{
		UTexture2D* Nothing = bPictures ? LoadObject<UTexture2D>(nullptr, TEXT("/Game/UI/Avatar/T_AvIcon_None.T_AvIcon_None"), nullptr, LOAD_NoWarn | LOAD_Quiet) : nullptr;
		Bind(AddTile(Wrap, TEXT("Yok"), Nothing, Look.Part(Kind) == 0), [Pick]() { Pick(0); });
	}
	for (const FRYAvatarPartRow* Row : All)
	{
		Bind(AddTile(Wrap, Row->DisplayName.ToString(), Row->Icon.LoadSynchronous(), Look.Part(Kind) == Row->Code), [Pick, Code = Row->Code]() { Pick(Code); });
	}
}

void UWBP_CharacterEditor::AddColors(const FString& Title, ERYAvatarColor Which, bool bCanBeOwn)
{
	UWrapBox* Wrap = AddWrap(Title);
	auto Add = [this, Wrap, Which](uint8 Code, const FLinearColor& Color, const TCHAR* Label)
	{
		const bool bChosen = Look.Color(Which) == Code;
		USizeBox* Size = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Fresh(TEXT("AvatarColorSize")));
		Size->SetWidthOverride(Label ? 84.f : 40.f);
		Size->SetHeightOverride(40.f);
		UButton* Button = RYUI::MakeFlatButton(WidgetTree, Fresh(TEXT("AvatarColor")), Label ? Label : TEXT(""), 12, Color);
		FButtonStyle Style = Button->GetStyle();
		const FLinearColor Rim = bChosen ? FLinearColor::White : FLinearColor(1.f, 1.f, 1.f, 0.14f);
		Style.SetNormal(RYUI::MakeRoundedBrush(Color, Rim, 8.f, bChosen ? 3.f : 1.f));
		Style.SetHovered(RYUI::MakeRoundedBrush(Color, FLinearColor(1.f, 1.f, 1.f, 0.7f), 8.f, 2.f));
		Button->SetStyle(Style);
		Size->AddChild(Button);
		Wrap->AddChildToWrapBox(Size);
		Bind(Button, [this, Which, Code]()
		{
			// brows, beard and moustache go along with the hair as long as they have its colour
			if (Which == ERYAvatarColor::Hair)
			{
				for (const ERYAvatarColor Other : { ERYAvatarColor::Brows, ERYAvatarColor::Beard, ERYAvatarColor::Moustache })
				{
					if (Look.Color(Other) == Look.Color(ERYAvatarColor::Hair))
					{
						Look.Color(Other) = Code;
					}
				}
			}
			Look.Color(Which) = Code;
			Changed(true);
		});
	};
	if (bCanBeOwn)
	{
		Add(0, RYStyle::BtnFill, TEXT("Kendi"));
	}
	for (const FRYAvatarColorRow* Row : FRYAvatarTables::ColorsOf(FRYAvatar::PaletteOf(Which)))
	{
		Add(Row->Code, Swatch(*Row), nullptr);
	}
}

void UWBP_CharacterEditor::AddPartColors(ERYAvatarSlot Kind)
{
	const FRYAvatarPartRow* Row = FRYAvatarTables::Part(Kind, Look.Part(Kind));
	const int32 Num = Row ? Row->NumTints : 0;
	if (Num > 0)
	{
		AddColors(TEXT("RENK"), FRYAvatar::ColorOf(Kind), true);
	}
	if (Num > 1)
	{
		AddColors(TEXT("İKİNCİ RENK"), FRYAvatar::ColorOf(Kind, true), true);
	}
}

void UWBP_CharacterEditor::AddReadyMade()
{
	UWrapBox* Wrap = AddWrap(TEXT("HAZIR KARAKTERLER"));
	for (const FName Row : FRYAvatarTables::PresetsOf(TEXT("Pick")))
	{
		const FRYAvatarPresetRow* Preset = FRYAvatarTables::Presets()->FindRow<FRYAvatarPresetRow>(Row, TEXT("Character editor"), false);
		const FRYAvatar Ready = FRYAvatarTables::Clean(FRYAvatarTables::Preset(Row));
		if (Preset && Ready.bSet)
		{
			UTexture2D* Icon = LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("/Game/UI/Avatar/T_AvIcon_%s.T_AvIcon_%s"), *Row.ToString(), *Row.ToString()), nullptr, LOAD_NoWarn | LOAD_Quiet);
			Bind(AddTile(Wrap, Preset->DisplayName.ToString(), Icon, Look == Ready), [this, Ready]() { Wear(Ready); });
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// What the player does
// ---------------------------------------------------------------------------------------------------------------------

void UWBP_CharacterEditor::Changed(bool bRebuildPage)
{
	bAsked = false;
	Say(Look == Saved ? TEXT("") : TEXT("Kaydedilmedi"), RYStyle::Warn);
	if (Stage)
	{
		Stage->Show(Look);
	}
	if (bRebuildPage)
	{
		BuildPage();
	}
}

void UWBP_CharacterEditor::Wear(const FRYAvatar& NewLook)
{
	Look = NewLook;
	Look.bSet = true;
	Changed(true);
}

void UWBP_CharacterEditor::Save()
{
	FRYAvatarTables::SaveOwn(Look);
	Saved = Look;
	bAsked = false;
	Say(TEXT("Kaydedildi"), RYStyle::Good);
}

void UWBP_CharacterEditor::Say(const FString& Text, const FLinearColor& Color)
{
	if (Status)
	{
		Status->SetText(FText::FromString(Text));
		Status->SetColorAndOpacity(FSlateColor(Color));
	}
}

void UWBP_CharacterEditor::Close()
{
	if (Look != Saved && !bAsked)
	{
		bAsked = true;
		Say(TEXT("Kaydedilmedi. Kaydetmeden çıkmak için bir daha bas."), RYStyle::Bad);
		return;
	}
	RemoveFromParent();
	if (OnClosed)
	{
		OnClosed();
	}
}

FReply UWBP_CharacterEditor::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		Close();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

FReply UWBP_CharacterEditor::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (InMouseEvent.GetEffectingButton() == EKeys::LeftMouseButton && Picture && Picture->GetCachedGeometry().IsUnderLocation(InMouseEvent.GetScreenSpacePosition()))
	{
		bTurning = true;
		return FReply::Handled().CaptureMouse(TakeWidget());
	}
	return FReply::Handled(); // nothing of the menu behind reacts
}

FReply UWBP_CharacterEditor::NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bTurning)
	{
		bTurning = false;
		return FReply::Handled().ReleaseMouseCapture().SetUserFocus(TakeWidget());
	}
	return Super::NativeOnMouseButtonUp(InGeometry, InMouseEvent);
}

FReply UWBP_CharacterEditor::NativeOnMouseMove(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bTurning && Stage)
	{
		Stage->Turn(-0.45f * static_cast<float>(InMouseEvent.GetCursorDelta().X));
		return FReply::Handled();
	}
	return Super::NativeOnMouseMove(InGeometry, InMouseEvent);
}

FReply UWBP_CharacterEditor::NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (Stage && Picture && Picture->GetCachedGeometry().IsUnderLocation(InMouseEvent.GetScreenSpacePosition()))
	{
		Stage->AddZoom(InMouseEvent.GetWheelDelta() > 0.f ? 0.9f : 1.11f);
		return FReply::Handled();
	}
	return Super::NativeOnMouseWheel(InGeometry, InMouseEvent);
}
